import os
import sys

from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

MODEL_NAME = "claude-sonnet-5"

# Longest edge, in pixels, that a rendered page image is scaled to before
# being sent to the API. Keeps token usage/cost predictable on large scans.
MAX_IMAGE_DIMENSION = 1568

# For documents longer than SMALL_DOC_THRESHOLD pages, only the first
# FIRST_N_PAGES and last LAST_N_PAGES are sent (static GCN fields live near
# the start, amendment dates live in a running table near the end; middle
# pages are typically maps/technical drawings with none of the 16 fields).
SMALL_DOC_THRESHOLD = 14
FIRST_N_PAGES = 6
LAST_N_PAGES = 6


def require_api_key() -> str:
    if not ANTHROPIC_API_KEY:
        print(
            "Loi: chua thiet lap ANTHROPIC_API_KEY.\n"
            "1. Tao API key tai https://console.anthropic.com/settings/keys\n"
            "2. Copy file .env.example thanh .env\n"
            "3. Dan API key vao file .env",
            file=sys.stderr,
        )
        sys.exit(1)
    return ANTHROPIC_API_KEY
