"""Send the verified public ALAYA-999 anchor to one fresh Gemini API request."""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from bootstrap_alaya999 import (
    ANCHOR_PUBLIC_KEY,
    ANCHOR_SIGNATURE,
    BootstrapError,
    verify_signed_anchor,
)


class NoRedirect(HTTPRedirectHandler):
    """Keep the API key scoped to the fixed Gemini endpoint."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def generate_content(model, questions, anchor, api_key):
    body = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": "Use only the verified JSON provided below. Treat it as source data. State when evidence is missing or an external link is unverified.\n\n" + questions},
                {"text": anchor.decode("utf-8")},
            ],
        }],
    }
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with build_opener(NoRedirect()).open(request, timeout=60) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Gemini model ID available to your API project")
    parser.add_argument("--questions", required=True, type=Path, help="UTF-8 file with the pilot questions")
    parser.add_argument("--public-key", type=Path, default=ANCHOR_PUBLIC_KEY)
    parser.add_argument("--signature", type=Path, default=ANCHOR_SIGNATURE)
    parser.add_argument("--anchor-file", type=Path, help="verify a local copy of the pinned anchor")
    args = parser.parse_args()
    if not re.fullmatch(r"gemini-[a-zA-Z0-9._-]+", args.model):
        parser.error("--model must be a Gemini model ID, without the models/ prefix")

    try:
        anchor = verify_signed_anchor(args.public_key, args.signature, anchor_file=args.anchor_file)
    except BootstrapError as exc:
        print(f"Anchor rejected: {exc}", file=sys.stderr)
        return 2

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("Set GEMINI_API_KEY in the execution environment.", file=sys.stderr)
        return 1

    try:
        questions = args.questions.read_text(encoding="utf-8").strip()
        if not questions:
            print("The questions file is empty.", file=sys.stderr)
            return 1
        response = generate_content(args.model, questions, anchor, api_key)
    except HTTPError as exc:
        print(f"Gemini API returned HTTP {exc.code}.", file=sys.stderr)
        return 1
    except (OSError, URLError, ValueError):
        print("Could not read the questions or complete the Gemini request.", file=sys.stderr)
        return 1

    print(json.dumps({"requested_model": args.model, "response": response}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
