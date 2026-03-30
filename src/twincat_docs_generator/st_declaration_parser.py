""" ST Declaration Parser """

import re

from twincat_docs_generator.model import STDeclarationEntry, STDeclarationSection, STParsedDeclaration

ATTRIBUTE_PATTERN = re.compile(r"^\{attribute\s+'.*'\}$", re.IGNORECASE)
FUNCTION_BLOCK_PATTERN = re.compile(r"^FUNCTION_BLOCK\s+([A-Za-z_][A-Za-z0-9_]*)$", re.IGNORECASE)
FUNCTION_PATTERN = re.compile(r"^FUNCTION\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+?);?$", re.IGNORECASE)
PROGRAM_PATTERN = re.compile(r"^PROGRAM\s+([A-Za-z_][A-Za-z0-9_]*)$", re.IGNORECASE)
TYPE_PATTERN = re.compile(r"^TYPE\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*$", re.IGNORECASE)
METHOD_PATTERN = re.compile(r"^METHOD\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s*:\s*(.+?))?;?$", re.IGNORECASE)
VAR_SECTION_PATTERN = re.compile(r"^(VAR(?:_[A-Z]+)*)(?:\s+(.*))?$", re.IGNORECASE)
VARIABLE_PATTERN = re.compile(
    r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*"
    r"(?:(?:AT)\s*(?P<address>[^:]+?)\s*)?"
    r":\s*(?P<type>.*?)(?:\s*:=\s*(?P<value>.*?))?\s*;\s*$"
)
MULTI_VARIABLE_PATTERN = re.compile(
    r"^(?P<names>[A-Za-z_][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z_][A-Za-z0-9_]*)+)\s*"
    r"(?:(?:AT)\s*(?P<address>[^:]+?)\s*)?"
    r":\s*(?P<type>.*?)(?:\s*:=\s*(?P<value>.*?))?\s*;\s*$"
)
ENUM_PATTERN = re.compile(
    r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*(?:\s*:=\s*(?P<value>.*?))?\s*(?:,)?\s*$"
)


# Parse Declaration Text
def parse_declaration_text(declaration_text: str, fallback_symbol_name: str) -> STParsedDeclaration:

    """ Parse Declaration Text """

    declaration_lines = declaration_text.splitlines()
    parser_diagnostics: list[str] = []
    attributes: list[str] = []
    sections: list[STDeclarationSection] = []

    symbol_kind = "Unknown"
    symbol_name = fallback_symbol_name
    return_type = ""
    header_line = ""
    symbol_leading_comment = ""
    symbol_inline_comment = ""

    current_section_name = ""
    current_section_kind = ""
    current_entries: list[STDeclarationEntry] = []
    pending_comment_lines: list[str] = []
    declaration_mode = "header"
    inside_block_comment = False

    # Flush Section
    def flush_section() -> None:

        nonlocal current_section_name
        nonlocal current_section_kind
        nonlocal current_entries

        if not current_section_name:

            return

        sections.append(
            STDeclarationSection(
                section_name=current_section_name,
                section_kind=current_section_kind,
                entries=list(current_entries),
            )
        )
        current_section_name = ""
        current_section_kind = ""
        current_entries = []

    # Flush Pending Comments
    def flush_pending_comments() -> str:

        nonlocal pending_comment_lines

        if not pending_comment_lines:

            return ""

        comment_text = "\n".join(comment_line for comment_line in pending_comment_lines if comment_line.strip()).strip()
        pending_comment_lines = []
        return comment_text

    # Clear Pending Comments With Diagnostic
    def clear_pending_comments_with_diagnostic(context_label: str) -> None:

        nonlocal pending_comment_lines

        if not pending_comment_lines:

            return

        comment_text = " ".join(comment_line.strip() for comment_line in pending_comment_lines if comment_line.strip())
        if comment_text:

            parser_diagnostics.append(f"Comment block could not be attached | {context_label} | {comment_text}")

        pending_comment_lines = []

    # Append Symbol Comment
    def append_symbol_comment(comment_text: str) -> None:

        nonlocal symbol_leading_comment

        if not comment_text:

            return

        if not symbol_leading_comment:

            symbol_leading_comment = comment_text
            return

        symbol_leading_comment = f"{symbol_leading_comment}\n{comment_text}".strip()

    # Append Raw Entry
    def append_raw_entry(raw_text: str, entry_status: str, inline_comment: str = "") -> None:

        current_entries.append(
            STDeclarationEntry(
                entry_name=raw_text.strip(),
                inline_comment=inline_comment,
                leading_comment=flush_pending_comments(),
                entry_status=entry_status,
                raw_text=raw_text,
            )
        )

    # Parse Header
    for declaration_line in declaration_lines:

        stripped_line = declaration_line.strip()
        if not stripped_line:

            continue

        if inside_block_comment:

            block_comment_lines, block_comment_closed = collect_block_comment_line(stripped_line)
            pending_comment_lines.extend(block_comment_lines)
            inside_block_comment = not block_comment_closed
            continue

        if stripped_line.startswith("//"):

            pending_comment_lines.append(stripped_line[2:].strip())
            continue

        if stripped_line.startswith("(*"):

            block_comment_lines, block_comment_closed = collect_block_comment_line(stripped_line)
            pending_comment_lines.extend(block_comment_lines)
            inside_block_comment = not block_comment_closed
            continue

        code_line, inline_comment = split_code_and_inline_comment(stripped_line)
        if not code_line:

            if inline_comment:

                pending_comment_lines.append(inline_comment)

            continue

        if ATTRIBUTE_PATTERN.match(code_line):

            attributes.append(code_line)
            continue

        header_line = code_line
        symbol_leading_comment = flush_pending_comments()
        symbol_inline_comment = inline_comment

        function_block_match = FUNCTION_BLOCK_PATTERN.match(code_line)
        if function_block_match:

            symbol_kind = "FUNCTION_BLOCK"
            symbol_name = function_block_match.group(1)
            break

        function_match = FUNCTION_PATTERN.match(code_line)
        if function_match:

            symbol_kind = "FUNCTION"
            symbol_name = function_match.group(1)
            return_type = function_match.group(2).strip()
            break

        program_match = PROGRAM_PATTERN.match(code_line)
        if program_match:

            symbol_kind = "PROGRAM"
            symbol_name = program_match.group(1)
            break

        method_match = METHOD_PATTERN.match(code_line)
        if method_match:

            symbol_kind = "METHOD"
            symbol_name = method_match.group(1)
            return_type = (method_match.group(2) or "").strip()
            break

        type_match = TYPE_PATTERN.match(code_line)
        if type_match:

            symbol_kind = "TYPE"
            symbol_name = type_match.group(1)
            break

        var_section_match = VAR_SECTION_PATTERN.match(code_line)
        if var_section_match:

            symbol_kind = "VAR_GLOBAL"
            header_line = code_line
            break

        parser_diagnostics.append(f"Unrecognized declaration header line | {code_line}")
        break

    # Parse Body
    inside_block_comment = False

    for declaration_line in declaration_lines:

        stripped_line = declaration_line.strip()
        if not stripped_line:

            continue

        if declaration_mode == "header":

            code_line, _ = split_code_and_inline_comment(stripped_line)
            if ATTRIBUTE_PATTERN.match(code_line):

                continue

            declaration_mode = "body"

            if code_line == header_line:

                if symbol_kind == "TYPE":

                    continue

                var_section_match = VAR_SECTION_PATTERN.match(code_line)
                if var_section_match:

                    current_section_name = code_line
                    current_section_kind = "var-section"

                continue

        # Collect Standalone Comments
        if inside_block_comment:

            block_comment_lines, block_comment_closed = collect_block_comment_line(stripped_line)
            pending_comment_lines.extend(block_comment_lines)
            inside_block_comment = not block_comment_closed
            continue

        if stripped_line.startswith("//"):

            pending_comment_lines.append(stripped_line[2:].strip())
            continue

        if stripped_line.startswith("(*"):

            block_comment_lines, block_comment_closed = collect_block_comment_line(stripped_line)
            pending_comment_lines.extend(block_comment_lines)
            inside_block_comment = not block_comment_closed
            continue

        code_line, inline_comment = split_code_and_inline_comment(stripped_line)
        if not code_line:

            if inline_comment:

                pending_comment_lines.append(inline_comment)

            continue

        # Open Struct Section
        if code_line == "STRUCT":

            clear_pending_comments_with_diagnostic("before-STRUCT")
            flush_section()
            current_section_name = "STRUCT"
            current_section_kind = "struct"
            continue

        # Close Struct Section
        if code_line == "END_STRUCT":

            clear_pending_comments_with_diagnostic("before-END_STRUCT")
            flush_section()
            continue

        # Open Enum Section
        if code_line == "(":

            clear_pending_comments_with_diagnostic("before-enum-open")
            flush_section()
            current_section_name = "ENUM"
            current_section_kind = "enum"
            continue

        # Close Enum Section
        if code_line.startswith(")") and current_section_kind == "enum":

            default_value = ""
            if ":=" in code_line:

                default_value = code_line.split(":=", 1)[1].rstrip(";").strip()

            if default_value:

                current_entries.append(
                    STDeclarationEntry(
                        entry_name="DEFAULT_VALUE",
                        initial_value=default_value,
                        inline_comment=inline_comment,
                        leading_comment=flush_pending_comments(),
                        entry_status="enum-default",
                        raw_text=code_line,
                    )
                )

            elif inline_comment:

                parser_diagnostics.append(f"Comment block could not be attached | enum-close-inline | {inline_comment}")

            clear_pending_comments_with_diagnostic("before-enum-close")
            flush_section()
            continue

        # Close VAR Section
        if code_line == "END_VAR":

            clear_pending_comments_with_diagnostic("before-END_VAR")
            flush_section()
            continue

        # Close Type
        if code_line == "END_TYPE":

            clear_pending_comments_with_diagnostic("before-END_TYPE")
            flush_section()
            continue

        # Open VAR Section
        var_section_match = VAR_SECTION_PATTERN.match(code_line)
        if var_section_match:

            clear_pending_comments_with_diagnostic("before-new-section")
            flush_section()
            current_section_name = code_line
            current_section_kind = "var-section"
            continue

        # Parse Section Entry
        if current_section_kind in {"var-section", "struct"}:

            variable_match = VARIABLE_PATTERN.match(code_line)
            if variable_match:

                address_spec = (variable_match.group("address") or "").strip()
                compact_at_warning = resolve_compact_at_warning(code_line, address_spec)
                if compact_at_warning:

                    parser_diagnostics.append(compact_at_warning)

                current_entries.append(
                    STDeclarationEntry(
                        entry_name=variable_match.group("name"),
                        entry_type=(variable_match.group("type") or "").strip(),
                        address_spec=address_spec,
                        initial_value=(variable_match.group("value") or "").strip(),
                        inline_comment=inline_comment,
                        leading_comment=flush_pending_comments(),
                        entry_status="parsed",
                        raw_text=code_line,
                    )
                )
                continue

            multi_variable_match = MULTI_VARIABLE_PATTERN.match(code_line)
            if multi_variable_match:

                entry_names = [entry_name.strip() for entry_name in multi_variable_match.group("names").split(",")]
                leading_comment = flush_pending_comments()
                address_spec = (multi_variable_match.group("address") or "").strip()
                compact_at_warning = resolve_compact_at_warning(code_line, address_spec)
                if compact_at_warning:

                    parser_diagnostics.append(compact_at_warning)

                for entry_index, entry_name in enumerate(entry_names):

                    current_entries.append(
                        STDeclarationEntry(
                            entry_name=entry_name,
                            entry_type=(multi_variable_match.group("type") or "").strip(),
                            address_spec=address_spec,
                            initial_value=(multi_variable_match.group("value") or "").strip(),
                            inline_comment=inline_comment,
                            leading_comment=leading_comment if entry_index == 0 else "",
                            entry_status="parsed",
                            raw_text=code_line,
                        )
                    )

                continue

            append_raw_entry(code_line, "raw-fragment", inline_comment=inline_comment)
            parser_diagnostics.append(f"Unparsed declaration line in section {current_section_name} | {code_line}")
            continue

        if current_section_kind == "enum":

            enum_line = code_line.rstrip(",")
            enum_match = ENUM_PATTERN.match(enum_line)
            if enum_match:

                current_entries.append(
                    STDeclarationEntry(
                        entry_name=enum_match.group("name"),
                        initial_value=(enum_match.group("value") or "").strip(),
                        inline_comment=inline_comment,
                        leading_comment=flush_pending_comments(),
                        entry_status="parsed",
                        raw_text=code_line,
                    )
                )
                continue

            append_raw_entry(code_line, "raw-fragment", inline_comment=inline_comment)
            parser_diagnostics.append(f"Unparsed enum line | {code_line}")
            continue

        # Preserve Unsectioned Fragments
        flush_section()
        current_section_name = "UNCLASSIFIED"
        current_section_kind = "raw"
        append_raw_entry(code_line, "raw-fragment", inline_comment=inline_comment)
        parser_diagnostics.append(f"Unclassified declaration line | {code_line}")

    append_symbol_comment(flush_pending_comments())
    flush_section()

    # Refine TYPE Kind
    if symbol_kind == "TYPE":

        symbol_kind = resolve_type_symbol_kind(sections)

    return STParsedDeclaration(
        symbol_kind=symbol_kind,
        symbol_name=symbol_name,
        return_type=return_type,
        header_line=header_line,
        leading_comment=symbol_leading_comment,
        inline_comment=symbol_inline_comment,
        attributes=attributes,
        sections=sections,
        parser_diagnostics=parser_diagnostics,
    )


# Split Code And Inline Comment
def split_code_and_inline_comment(stripped_line: str) -> tuple[str, str]:

    """ Split Code And Inline Comment """

    code_line = stripped_line
    inline_comment = ""

    line_comment_index = stripped_line.find("//")
    block_comment_match = re.search(r"\(\*(.*?)\*\)\s*$", stripped_line)

    if line_comment_index >= 0 and (block_comment_match is None or line_comment_index < block_comment_match.start()):

        code_line = stripped_line[:line_comment_index].rstrip()
        inline_comment = stripped_line[line_comment_index + 2 :].strip()

    elif block_comment_match is not None and block_comment_match.start() > 0:

        code_line = stripped_line[: block_comment_match.start()].rstrip()
        inline_comment = block_comment_match.group(1).strip()

    return code_line, inline_comment


# Collect Block Comment Line
def collect_block_comment_line(stripped_line: str) -> tuple[list[str], bool]:

    """ Collect Block Comment Line """

    if stripped_line.startswith("(*") and stripped_line.endswith("*)"):

        return [stripped_line[2:-2].strip()], True

    if stripped_line.startswith("(*"):

        return [stripped_line[2:].strip()], False

    if stripped_line.endswith("*)"):

        return [stripped_line[:-2].strip()], True

    return [stripped_line], False


# Resolve Type Symbol Kind
def resolve_type_symbol_kind(sections: list[STDeclarationSection]) -> str:

    """ Resolve Type Symbol Kind """

    section_kinds = {section.section_kind for section in sections}

    if "struct" in section_kinds:

        return "STRUCT"

    if "enum" in section_kinds:

        return "ENUMERATE"

    return "TYPE"


# Resolve Compact AT Warning
def resolve_compact_at_warning(declaration_line: str, address_spec: str) -> str:

    """ Resolve Compact AT Warning """

    if not address_spec:

        return ""

    if "AT%" not in declaration_line.upper():

        return ""

    return f"Compact AT address syntax should be normalized in source | {declaration_line.strip()}"
