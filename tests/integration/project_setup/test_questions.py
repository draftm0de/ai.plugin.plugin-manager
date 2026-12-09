"""R55: the question command of the state helper."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())


class QuestionCommand(unittest.TestCase):
    def test_the_command_answers_in_the_saved_language_and_writes_nothing(self):
        helper = str(ROOT / "skills/setup/scripts/setup_state.py")
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / ".project").mkdir()
            (project / ".project/operator.json").write_text('{"version": 1, "language": "de"}')
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    helper,
                    "questions",
                    "--target",
                    directory,
                    "--message-language",
                    "en",
                ],
                capture_output=True,
                text=True,
            )
            answer = json.loads(result.stdout)
            self.assertEqual(
                (0, "de", "Wer ist der Herausgeber?"),
                (
                    result.returncode,
                    answer["language"],
                    answer["questions"]["publisher"]["question"],
                ),
            )
            self.assertEqual(["operator.json"], [p.name for p in (project / ".project").iterdir()])


if __name__ == "__main__":
    unittest.main()
