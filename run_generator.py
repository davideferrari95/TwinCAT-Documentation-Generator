""" Run Generator """

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent
SOURCE_ROOT = PROJECT_ROOT / "src"


# Insert Source Root
if str(SOURCE_ROOT) not in sys.path:

    sys.path.insert(0, str(SOURCE_ROOT))

from twincat_docs_generator.cli import main


if __name__ == "__main__":

    main()
