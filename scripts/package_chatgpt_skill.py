"""Package the repo's `start` skill for upload to ChatGPT Skills."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / ".agents" / "skills" / "football-web-research"
OUTPUT = ROOT / "chatgpt" / "football-booking-start.zip"


def main() -> None:
    files = (
        ("SKILL.md", SKILL_DIR / "SKILL.md"),
        ("agents/openai.yaml", SKILL_DIR / "agents" / "openai.yaml"),
        ("references/feed-schema.md", SKILL_DIR / "references" / "feed-schema.md"),
    )
    missing = [str(path) for _, path in files if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing skill package files: " + ", ".join(missing))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w", compression=ZIP_DEFLATED) as archive:
        for archive_name, source_path in files:
            archive.write(source_path, archive_name)
    print(f"Created ChatGPT skill package: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
