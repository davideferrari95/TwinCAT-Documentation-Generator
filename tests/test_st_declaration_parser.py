""" ST Declaration Parser Tests """

from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"

if str(SOURCE_ROOT) not in sys.path:

    sys.path.insert(0, str(SOURCE_ROOT))

from twincat_docs_generator.st_declaration_parser import parse_declaration_text


# Test Function Block With Comments And Var Input
def test_parse_function_block_with_comments_and_var_input() -> None:

    """ Test Parse Function Block With Comments And Var Input """

    declaration_text = "\n".join(
        [
            "// Main motor controller",
            "FUNCTION_BLOCK FB_MotorController",
            "VAR_INPUT",
            "    // Requested speed",
            "    target_speed : LREAL := 0.0; // rpm",
            "END_VAR",
        ]
    )

    parsed_declaration = parse_declaration_text(declaration_text, "FallbackName")

    assert parsed_declaration.symbol_kind == "FUNCTION_BLOCK", "Expected function block symbol kind."
    assert parsed_declaration.symbol_name == "FB_MotorController", "Expected parsed symbol name."
    assert parsed_declaration.leading_comment == "Main motor controller", "Expected attached symbol comment."
    assert any(section.section_name == "VAR_INPUT" for section in parsed_declaration.sections), "Expected VAR_INPUT section."
    assert any("Unclassified declaration line | FUNCTION_BLOCK FB_MotorController" == diagnostic for diagnostic in parsed_declaration.parser_diagnostics), (
        "Expected current header fallback diagnostic."
    )

    input_section = next(section for section in parsed_declaration.sections if section.section_name == "VAR_INPUT")
    assert input_section.section_name == "VAR_INPUT", "Expected VAR_INPUT section name."
    assert input_section.section_kind == "var-section", "Expected var-section kind."
    assert len(input_section.entries) == 1, "Expected one parsed input entry."

    input_entry = input_section.entries[0]
    assert input_entry.entry_name == "target_speed", "Expected parsed input entry name."
    assert input_entry.entry_type == "LREAL", "Expected parsed input entry type."
    assert input_entry.initial_value == "0.0", "Expected parsed initial value."
    assert input_entry.inline_comment == "rpm", "Expected attached inline comment."
    assert input_entry.leading_comment == "Requested speed", "Expected attached leading comment."


# Test Parse Struct Type Declaration
def test_parse_struct_type_declaration() -> None:

    """ Test Parse Struct Type Declaration """

    declaration_text = "\n".join(
        [
            "TYPE ST_MotorConfig :",
            "STRUCT",
            "    max_speed : LREAL;",
            "    enable_brake : BOOL := TRUE;",
            "END_STRUCT",
            "END_TYPE",
        ]
    )

    parsed_declaration = parse_declaration_text(declaration_text, "FallbackName")

    assert parsed_declaration.symbol_kind == "STRUCT", "Expected refined struct symbol kind."
    assert parsed_declaration.symbol_name == "ST_MotorConfig", "Expected parsed type name."
    assert len(parsed_declaration.sections) == 1, "Expected one struct section."

    struct_section = parsed_declaration.sections[0]
    assert struct_section.section_kind == "struct", "Expected struct section kind."
    assert [entry.entry_name for entry in struct_section.entries] == ["max_speed", "enable_brake"], "Expected parsed struct members."


# Test Parse Enum Type Declaration
def test_parse_enum_type_declaration() -> None:

    """ Test Parse Enum Type Declaration """

    declaration_text = "\n".join(
        [
            "TYPE E_MotorState :",
            "(",
            "    Idle := 0,",
            "    Running := 1,",
            "    Fault := 2",
            ");",
            "END_TYPE",
        ]
    )

    parsed_declaration = parse_declaration_text(declaration_text, "FallbackName")

    assert parsed_declaration.symbol_kind == "ENUMERATE", "Expected refined enumerate symbol kind."
    assert parsed_declaration.symbol_name == "E_MotorState", "Expected parsed enum type name."
    assert len(parsed_declaration.sections) == 1, "Expected one enum section."

    enum_section = parsed_declaration.sections[0]
    assert enum_section.section_kind == "enum", "Expected enum section kind."
    assert [entry.entry_name for entry in enum_section.entries] == ["Idle", "Running", "Fault"], "Expected parsed enum entries."
    assert [entry.initial_value for entry in enum_section.entries] == ["0", "1", "2"], "Expected parsed enum values."


# Test Compact Address Warning
def test_parse_compact_address_warning() -> None:

    """ Test Compact Address Warning """

    declaration_text = "\n".join(
        [
            "VAR_GLOBAL",
            "    output_ready AT%Q* : BOOL;",
            "END_VAR",
        ]
    )

    parsed_declaration = parse_declaration_text(declaration_text, "GVL_Fallback")

    assert parsed_declaration.symbol_kind == "VAR_GLOBAL", "Expected VAR_GLOBAL symbol kind."
    assert parsed_declaration.sections, "Expected parsed declaration sections."
    assert any("Compact AT address syntax should be normalized in source" in diagnostic for diagnostic in parsed_declaration.parser_diagnostics), (
        "Expected compact AT warning diagnostic."
    )
