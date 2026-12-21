"""Generates a Swift 6 wrapper around a Core ML package from the package's description.

Pure text work: it needs no ML libraries, so it runs in the light server process.
"""

from __future__ import annotations

import re
from typing import Any

TYPE_NAME_RE = re.compile(r"^[A-Z][A-Za-z0-9]{0,63}$")
FEATURE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
RESOURCE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
NOTE_MAX = 300
MACOS_FOR_IOS = {15: "12.0", 16: "13.0", 17: "14.0", 18: "15.0", 26: "26.0"}
SWIFT_KEYWORDS = frozenset(
    """associatedtype class deinit enum extension fileprivate func import init inout internal let open operator
    private precedencegroup protocol public rethrows static struct subscript typealias var break case catch continue
    default defer do else fallthrough for guard if in repeat return throw switch where while Any as await false is
    nil self Self super throws true try Type Protocol""".split()
)


# Names that would shadow a Swift, Foundation or Core ML type used by the generated file.
RESERVED_TYPE_NAMES = frozenset(
    """Task Error URL Bundle Data Date UUID String Int Float Double Bool Character Array Dictionary Set Optional Result
    Void Never Sendable Codable Equatable Hashable AnyObject Foundation CoreML Swift NSNumber MLModel MLMultiArray
    MLFeatureProvider MLFeatureValue MLDictionaryFeatureProvider MLModelConfiguration MLComputeUnits
    MLMultiArrayDataType""".split()
)


def xcode_class_name(stem: str) -> str:
    """The name of the class Xcode generates for a model file with this stem (letters and digits kept, the rest becomes _)."""
    name = re.sub(r"[^A-Za-z0-9]", "_", stem)
    return name[:1].upper() + name[1:] if name else name


class WrapperProblem(ValueError):
    """The package cannot be wrapped; the message says why and what to do."""


def type_name_from(stem: str) -> str:
    """CamelCase a file stem into a Swift type name, or return an empty string when nothing usable is left."""
    parts = re.findall(r"[A-Za-z0-9]+", stem)
    name = "".join(part[:1].upper() + part[1:] for part in parts)
    if name and name[0].isdigit():
        name = "Model" + name
    return name[:64] if TYPE_NAME_RE.fullmatch(name[:64] or "x") else ""


def identifier_from(feature_name: str, taken: set[str]) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", feature_name)
    if not parts:
        parts = ["value"]
    first, rest = parts[0], parts[1:]
    name = first[:1].lower() + first[1:] + "".join(part[:1].upper() + part[1:] for part in rest)
    if name[0].isdigit():
        name = "feature" + name[:1].upper() + name[1:]
    if name in SWIFT_KEYWORDS:
        name += "Value"
    candidate, number = name, 2
    while candidate in taken:
        candidate = f"{name}{number}"
        number += 1
    taken.add(candidate)
    return candidate


def clean_note(note: str | None) -> str:
    if not note:
        return ""
    text = " ".join(note.split())
    if not text.isascii() or not text.isprintable():
        raise WrapperProblem("preprocessing_note may only hold plain ASCII text.")
    if len(text) > NOTE_MAX:
        raise WrapperProblem(f"preprocessing_note is longer than {NOTE_MAX} characters.")
    return text


def availability(minimum_ios: int) -> tuple[int, str]:
    """The wrapper loads the model with the async API, which needs iOS 16, so it never goes below that."""
    ios = max(minimum_ios, 16)
    macos = MACOS_FOR_IOS.get(ios)
    if macos is None:
        macos = f"{ios - 3}.0" if ios < 26 else f"{ios}.0"
    return ios, macos


def _check_features(info: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    inputs, outputs = info.get("inputs") or [], info.get("outputs") or []
    if not inputs or not outputs:
        raise WrapperProblem("The package has no inputs or no outputs to wrap.")
    for feature in inputs + outputs:
        if not FEATURE_NAME_RE.fullmatch(str(feature.get("name", ""))):
            raise WrapperProblem(f"The feature name {feature.get('name')!r} has characters the wrapper does not support.")
    for feature in inputs:
        if feature.get("kind") != "multiArrayType":
            raise WrapperProblem(
                f"Input '{feature['name']}' is not a multi-array (it is {feature.get('kind')}). "
                "Only multi-array inputs are supported, as the conversion tool creates them."
            )
        shape = feature.get("shape") or []
        if not shape or any(dim <= 0 for dim in shape) or feature.get("shape_range"):
            raise WrapperProblem(f"Input '{feature['name']}' does not have a fixed shape. Only fixed shapes are supported.")
        if feature.get("dtype") != "FLOAT32":
            raise WrapperProblem(
                f"Input '{feature['name']}' is {feature.get('dtype')}, not FLOAT32. Convert the model with float32 inputs."
            )
    for feature in outputs:
        if feature.get("kind") != "multiArrayType":
            raise WrapperProblem(f"Output '{feature['name']}' is not a multi-array (it is {feature.get('kind')}).")
    return inputs, outputs


def _swift_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render(info: dict[str, Any], type_name: str, resource: str, note: str | None = None) -> str:
    if not TYPE_NAME_RE.fullmatch(type_name):
        raise WrapperProblem("type_name must start with a capital letter and hold only letters and digits (up to 64).")
    if type_name in SWIFT_KEYWORDS or type_name in RESERVED_TYPE_NAMES:
        raise WrapperProblem(f"{type_name} is a Swift, Foundation or Core ML name and would shadow it in the generated file. Pass another type_name, for example {type_name}Model.")
    if not RESOURCE_RE.fullmatch(resource):
        raise WrapperProblem("The package name has characters that a bundle resource name cannot hold safely.")
    inputs, outputs = _check_features(info)
    text_note = clean_note(note)
    minimum = int(re.sub(r"\D", "", str(info.get("minimum_ios", "16"))) or 16)
    ios, macos = availability(minimum)
    attribute = f"@available(iOS {ios}.0, macOS {macos}, *)"

    taken: set[str] = set()
    in_names = [(f, identifier_from(f["name"], taken)) for f in inputs]
    taken = set()
    out_names = [(f, identifier_from(f["name"], taken)) for f in outputs]
    tensor, error, protocol = f"{type_name}Tensor", f"{type_name}Error", f"{type_name}Predicting"
    input_type, output_type = f"{type_name}Input", f"{type_name}Output"

    lines: list[str] = []
    add = lines.append
    add("// Generated by the ondevice-lab plugin for Claude Code. You can edit this file.")
    add("//")
    add(f"// Model: {resource}.mlpackage (minimum iOS {minimum} in the package; this wrapper needs iOS {ios}).")
    add("// Add the .mlpackage to your app target. Xcode compiles it into a .mlmodelc inside the app bundle.")
    add("// Tensors are plain [Float] arrays in row-major (C) order, so values can cross concurrency domains.")
    add(f"// Preprocessing: {text_note or 'not recorded. Apply the same preprocessing you used when you converted the model.'}")
    for feature, name in in_names:
        add(f"// Input '{feature['name']}': shape {feature['shape']}, Float32.")
    add("")
    add("import CoreML")
    add("import Foundation")
    add("")
    add(f"/// Errors thrown by `{type_name}`.")
    add(f"public enum {error}: Error, Sendable, Equatable {{")
    add("    case modelNotFound(String)")
    add("    case inputSizeMismatch(name: String, expected: Int, actual: Int)")
    add("    case modelNotLoaded")
    add("    case outputMissing(String)")
    add("}")
    add("")
    add("/// A tensor read back from the model: its shape and its values in row-major order.")
    add(f"public struct {tensor}: Sendable, Equatable {{")
    add("    public let shape: [Int]")
    add("    public let values: [Float]")
    add("}")
    add("")
    add(f"public struct {input_type}: Sendable {{")
    for feature, name in in_names:
        add(f"    /// Model input '{feature['name']}', {feature['shape']} in row-major order.")
        add(f"    public var {name}: [Float]")
        add(f"    public static let {name}Shape: [Int] = {feature['shape']}")
    add("")
    add("    public init(" + ", ".join(f"{name}: [Float]" for _, name in in_names) + ") {")
    for _, name in in_names:
        add(f"        self.{name} = {name}")
    add("    }")
    add("}")
    add("")
    add(f"public struct {output_type}: Sendable {{")
    for feature, name in out_names:
        add(f"    /// Model output '{feature['name']}'.")
        add(f"    public let {name}: {tensor}")
    add("}")
    add("")
    add("/// The small surface your app depends on. A future Core AI implementation can conform to it too.")
    add(protocol_decl(attribute, protocol, input_type, output_type))
    add("")
    add("/// Loads the model once, on first use, and runs predictions off the main thread.")
    add(attribute)
    add(f"public actor {type_name}: {protocol} {{")
    add("    private let modelURL: URL")
    add("    private let computeUnits: MLComputeUnits")
    add("    private var model: MLModel?")
    add("    private var loading: Task<Void, Error>?")
    add("")
    add("    public init(modelURL: URL, computeUnits: MLComputeUnits = .all) {")
    add("        self.modelURL = modelURL")
    add("        self.computeUnits = computeUnits")
    add("    }")
    add("")
    add("    /// Uses the compiled model that Xcode puts in the app bundle.")
    add(f"    public init(bundle: Bundle = .main, resource: String = {_swift_string(resource)}, computeUnits: MLComputeUnits = .all) throws {{")
    add('        guard let url = bundle.url(forResource: resource, withExtension: "mlmodelc") else {')
    add(f"            throw {error}.modelNotFound(resource)")
    add("        }")
    add("        self.init(modelURL: url, computeUnits: computeUnits)")
    add("    }")
    add("")
    add(f"    public func predict(_ input: {input_type}) async throws -> {output_type} {{")
    add("        try await prepare()")
    add("        guard let model else {")
    add(f"            throw {error}.modelNotLoaded")
    add("        }")
    add("        var features: [String: MLFeatureValue] = [:]")
    for feature, name in in_names:
        add(
            f"        features[{_swift_string(feature['name'])}] = MLFeatureValue(multiArray: "
            f"try Self.makeArray(input.{name}, shape: {input_type}.{name}Shape, name: {_swift_string(feature['name'])}))"
        )
    add("        let result = try Self.run(model, MLDictionaryFeatureProvider(dictionary: features))")
    add(f"        return {output_type}(")
    for index, (feature, name) in enumerate(out_names):
        comma = "," if index < len(out_names) - 1 else ""
        add(f"            {name}: try Self.readTensor(result, name: {_swift_string(feature['name'])}){comma}")
    add("        )")
    add("    }")
    add("")
    add("    private func prepare() async throws {")
    add("        if model != nil {")
    add("            return")
    add("        }")
    add("        let task: Task<Void, Error>")
    add("        if let existing = loading {")
    add("            task = existing")
    add("        } else {")
    add("            task = Task { try await self.load() }")
    add("            loading = task")
    add("        }")
    add("        do {")
    add("            try await task.value")
    add("        } catch {")
    add("            loading = nil")
    add("            throw error")
    add("        }")
    add("    }")
    add("")
    add("    private func load() async throws {")
    add("        let configuration = MLModelConfiguration()")
    add("        configuration.computeUnits = computeUnits")
    add("        model = try await MLModel.load(contentsOf: modelURL, configuration: configuration)")
    add("    }")
    add("")
    add("    /// Synchronous on purpose: it keeps the blocking prediction call off the async overload.")
    add("    private static func run(_ model: MLModel, _ provider: MLFeatureProvider) throws -> MLFeatureProvider {")
    add("        try model.prediction(from: provider)")
    add("    }")
    add("")
    add("    private static func makeArray(_ values: [Float], shape: [Int], name: String) throws -> MLMultiArray {")
    add("        let expected = shape.reduce(1, *)")
    add("        guard values.count == expected else {")
    add(f"            throw {error}.inputSizeMismatch(name: name, expected: expected, actual: values.count)")
    add("        }")
    add("        let array = try MLMultiArray(shape: shape.map { NSNumber(value: $0) }, dataType: .float32)")
    add("        array.withUnsafeMutableBytes { destination, _ in")
    add("            values.withUnsafeBytes { source in")
    add("                destination.copyMemory(from: source)")
    add("            }")
    add("        }")
    add("        return array")
    add("    }")
    add("")
    add(f"    private static func readTensor(_ provider: MLFeatureProvider, name: String) throws -> {tensor} {{")
    add("        guard let array = provider.featureValue(for: name)?.multiArrayValue else {")
    add(f"            throw {error}.outputMissing(name)")
    add("        }")
    add("        let shape = array.shape.map(\\.intValue)")
    add("        let strides = array.strides.map(\\.intValue)")
    add("        let count = shape.reduce(1, *)")
    add("        var values = [Float](repeating: 0, count: count)")
    add("        var index = [Int](repeating: 0, count: shape.count)")
    add("        for linear in 0..<count {")
    add("            var offset = 0")
    add("            for axis in 0..<shape.count {")
    add("                offset += index[axis] * strides[axis]")
    add("            }")
    add("            values[linear] = array[offset].floatValue")
    add("            var axis = shape.count - 1")
    add("            while axis >= 0 {")
    add("                index[axis] += 1")
    add("                if index[axis] < shape[axis] {")
    add("                    break")
    add("                }")
    add("                index[axis] = 0")
    add("                axis -= 1")
    add("            }")
    add("        }")
    add(f"        return {tensor}(shape: shape, values: values)")
    add("    }")
    add("}")
    return "\n".join(lines) + "\n"


def protocol_decl(attribute: str, protocol: str, input_type: str, output_type: str) -> str:
    return f"{attribute}\npublic protocol {protocol}: Sendable {{\n    func predict(_ input: {input_type}) async throws -> {output_type}\n}}"
