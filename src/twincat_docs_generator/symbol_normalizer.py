""" Symbol Normalizer """

from twincat_docs_generator.model import (
    NormalizedChildSymbol,
    NormalizedSymbolMember,
    NormalizedTopLevelSymbol,
    STDeclarationEntry,
    STDeclarationSection,
    TwinCATFileRecord,
    TwinCATPouActionRecord,
    TwinCATPouMethodRecord,
)
from twincat_docs_generator.semantic_analyzer import (
    build_action_semantic_description,
    build_file_semantic_description,
    build_method_semantic_description,
)


# Build Normalized Symbols
def build_normalized_symbols(file_records: list[TwinCATFileRecord], diagnostics: list[str]) -> list[NormalizedTopLevelSymbol]:

    """ Build Normalized Symbols """

    normalized_symbols: list[NormalizedTopLevelSymbol] = []

    for file_record in file_records:

        if file_record.parsed_declaration is None:

            diagnostics.append(f"Symbol normalization skipped because no parsed declaration is available | {file_record.relative_path}")
            continue

        normalized_symbol = normalize_file_record(file_record)
        normalized_symbols.append(normalized_symbol)

        if normalized_symbol.normalization_status != "normalized":

            diagnostics.append(
                f"Symbol normalization fallback | {file_record.relative_path} | {normalized_symbol.normalization_note}"
            )

        if normalized_symbol.semantic_description is not None and normalized_symbol.semantic_description.clarification_needed:

            diagnostics.append(
                f"Semantic clarification needed | {file_record.relative_path} | "
                f"{normalized_symbol.symbol_name} | {normalized_symbol.semantic_description.clarification_reason}"
            )

        for child_symbol in normalized_symbol.child_symbols:

            if child_symbol.semantic_description is not None and child_symbol.semantic_description.clarification_needed:

                diagnostics.append(
                    f"Semantic clarification needed | {file_record.relative_path} | "
                    f"{normalized_symbol.symbol_name}.{child_symbol.child_name} | "
                    f"{child_symbol.semantic_description.clarification_reason}"
                )

    return normalized_symbols


# Normalize File Record
def normalize_file_record(file_record: TwinCATFileRecord) -> NormalizedTopLevelSymbol:

    """ Normalize File Record """

    parsed_declaration = file_record.parsed_declaration
    assert parsed_declaration is not None, f"Parsed declaration is required for normalization | {file_record.relative_path}"

    normalized_members: list[NormalizedSymbolMember] = []
    normalized_child_symbols: list[NormalizedChildSymbol] = []

    for declaration_section in parsed_declaration.sections:

        normalized_members.extend(normalize_section_members(declaration_section))

    for method_record in file_record.pou_method_records:

        normalized_child_symbols.append(normalize_method_record(method_record))

    for action_record in file_record.pou_action_records:

        normalized_child_symbols.append(normalize_action_record(action_record))

    normalization_note = ""
    normalization_status = "normalized"
    semantic_description = build_file_semantic_description(file_record)

    if not normalized_members and parsed_declaration.symbol_kind not in {
        "FUNCTION",
        "FUNCTION_BLOCK",
        "PROGRAM",
        "STRUCT",
        "ENUMERATE",
        "TYPE",
        "VAR_GLOBAL",
    }:

        normalization_status = "partial"
        normalization_note = "No normalized members were produced and the symbol kind is not yet part of the main normalization path."

    return NormalizedTopLevelSymbol(
        symbol_name=parsed_declaration.symbol_name,
        symbol_kind=parsed_declaration.symbol_kind,
        source_relative_path=file_record.relative_path,
        folder_path=file_record.folder_path,
        source_object_type=file_record.container_tag,
        return_type=parsed_declaration.return_type,
        leading_comment=parsed_declaration.leading_comment,
        inline_comment=parsed_declaration.inline_comment,
        attributes=list(parsed_declaration.attributes),
        members=normalized_members,
        child_symbols=normalized_child_symbols,
        semantic_description=semantic_description,
        normalization_status=normalization_status,
        normalization_note=normalization_note,
    )


# Normalize Section Members
def normalize_section_members(declaration_section: STDeclarationSection) -> list[NormalizedSymbolMember]:

    """ Normalize Section Members """

    normalized_members: list[NormalizedSymbolMember] = []

    for declaration_entry in declaration_section.entries:

        normalized_members.append(normalize_declaration_entry(declaration_section, declaration_entry))

    return normalized_members


# Normalize Declaration Entry
def normalize_declaration_entry(
    declaration_section: STDeclarationSection,
    declaration_entry: STDeclarationEntry,
) -> NormalizedSymbolMember:

    """ Normalize Declaration Entry """

    member_kind = "field"
    if declaration_section.section_kind == "enum":

        member_kind = "enum-value"

    elif declaration_section.section_kind == "raw":

        member_kind = "raw-fragment"

    elif declaration_section.section_name.startswith("VAR_") or declaration_section.section_name == "VAR":

        member_kind = "variable"

    return NormalizedSymbolMember(
        member_name=declaration_entry.entry_name,
        member_group=declaration_section.section_name,
        member_kind=member_kind,
        member_type=declaration_entry.entry_type,
        initial_value=declaration_entry.initial_value,
        inline_comment=declaration_entry.inline_comment,
        leading_comment=declaration_entry.leading_comment,
    )


# Normalize Method Record
def normalize_method_record(method_record: TwinCATPouMethodRecord) -> NormalizedChildSymbol:

    """ Normalize Method Record """

    normalized_members: list[NormalizedSymbolMember] = []
    attributes: list[str] = []
    return_type = ""

    if method_record.parsed_declaration is not None:

        attributes = list(method_record.parsed_declaration.attributes)
        return_type = method_record.parsed_declaration.return_type

        for declaration_section in method_record.parsed_declaration.sections:

            normalized_members.extend(normalize_section_members(declaration_section))

    return NormalizedChildSymbol(
        child_name=method_record.method_name,
        child_kind="METHOD",
        folder_path=method_record.folder_path,
        return_type=return_type,
        implementation_present=method_record.implementation_present,
        leading_comment=method_record.parsed_declaration.leading_comment if method_record.parsed_declaration else "",
        inline_comment=method_record.parsed_declaration.inline_comment if method_record.parsed_declaration else "",
        attributes=attributes,
        members=normalized_members,
        semantic_description=build_method_semantic_description(method_record),
    )


# Normalize Action Record
def normalize_action_record(action_record: TwinCATPouActionRecord) -> NormalizedChildSymbol:

    """ Normalize Action Record """

    return NormalizedChildSymbol(
        child_name=action_record.action_name,
        child_kind="ACTION",
        folder_path=action_record.folder_path,
        implementation_present=action_record.implementation_present,
        semantic_description=build_action_semantic_description(action_record),
    )
