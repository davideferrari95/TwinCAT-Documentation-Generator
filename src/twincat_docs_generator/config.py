""" CLI Configuration """

from dataclasses import dataclass
from pathlib import Path
import tomllib

from twincat_docs_generator.model import resolve_absolute_path


SUPPORTED_GENERATE_CONFIG_KEYS = (
    "project_path",
    "output_root",
    "publish_target",
    "site_mode",
    "release_hidden_section_keys",
    "skip_sphinx_build",
    "clean_output",
)


@dataclass(frozen=True)
class GenerateCommandConfig:

    """ Generate Command Config """

    project_path: str = ""
    output_root: str = ""
    publish_target: str = ""
    site_mode: str = ""
    release_hidden_section_keys: list[str] | tuple[str, ...] = ()
    skip_sphinx_build: bool = False
    clean_output: bool = False


# Load Generate Command Config
def load_generate_command_config(config_path: Path) -> GenerateCommandConfig:

    """ Load Generate Command Config """

    # Read Config File
    resolved_config_path = config_path.resolve()
    config_dictionary = tomllib.loads(resolved_config_path.read_text(encoding="utf-8"))
    generate_dictionary = config_dictionary.get("generate", {})

    # Validate Config Shape
    assert isinstance(generate_dictionary, dict), "Expected [generate] table in config file."
    unsupported_keys = sorted(set(generate_dictionary) - set(SUPPORTED_GENERATE_CONFIG_KEYS))
    assert not unsupported_keys, f"Unsupported generate config keys: {', '.join(unsupported_keys)}"

    project_path = resolve_config_path_value(generate_dictionary.get("project_path", ""), resolved_config_path)
    output_root = resolve_config_path_value(generate_dictionary.get("output_root", ""), resolved_config_path)
    publish_target = generate_dictionary.get("publish_target", "")
    site_mode = generate_dictionary.get("site_mode", "")
    release_hidden_section_keys = generate_dictionary.get("release_hidden_section_keys", [])
    skip_sphinx_build = generate_dictionary.get("skip_sphinx_build", False)
    clean_output = generate_dictionary.get("clean_output", False)

    # Validate Config Values
    assert isinstance(project_path, str), "Config key 'project_path' must be a string."
    assert isinstance(output_root, str), "Config key 'output_root' must be a string."
    assert isinstance(publish_target, str), "Config key 'publish_target' must be a string."
    assert isinstance(site_mode, str), "Config key 'site_mode' must be a string."
    assert isinstance(release_hidden_section_keys, list), "Config key 'release_hidden_section_keys' must be an array of strings."
    assert all(isinstance(section_key, str) for section_key in release_hidden_section_keys), (
        "Config key 'release_hidden_section_keys' must contain only strings."
    )
    assert isinstance(skip_sphinx_build, bool), "Config key 'skip_sphinx_build' must be a boolean."
    assert isinstance(clean_output, bool), "Config key 'clean_output' must be a boolean."

    return GenerateCommandConfig(
        project_path=project_path,
        output_root=output_root,
        publish_target=publish_target,
        site_mode=site_mode,
        release_hidden_section_keys=release_hidden_section_keys,
        skip_sphinx_build=skip_sphinx_build,
        clean_output=clean_output,
    )


# Resolve Config Path Value
def resolve_config_path_value(path_value: str, config_path: Path) -> str:

    """ Resolve Config Path Value """

    if not path_value:

        return ""

    raw_path = Path(path_value)
    if raw_path.is_absolute():

        return resolve_absolute_path(raw_path)

    return resolve_absolute_path(config_path.parent / raw_path)
