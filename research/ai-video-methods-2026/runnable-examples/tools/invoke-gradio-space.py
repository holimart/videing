#!/usr/bin/env python3
"""Discover or invoke a user-selected public Gradio Space."""

import argparse
import json
import os


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("space", help="Hugging Face owner/space selected by the user")
    parser.add_argument("--api-name")
    parser.add_argument("--args-json", default="[]", help="JSON positional argument array")
    parser.add_argument("--kwargs-json", default="{}", help="JSON named argument object")
    parser.add_argument("--token-env", default="HF_TOKEN")
    parser.add_argument("--execute", action="store_true", help="connect/invoke; default is network-free dry-run")
    args = parser.parse_args(argv)
    try:
        positional = json.loads(args.args_json)
        named = json.loads(args.kwargs_json)
        if not isinstance(positional, list) or not isinstance(named, dict):
            raise ValueError("--args-json must be an array and --kwargs-json an object")
        request = {"space": args.space, "api_name": args.api_name, "args": positional, "kwargs": named}
        if not args.execute:
            print(json.dumps(request, indent=2))
            return 0
        try:
            from gradio_client import Client
        except ImportError as exc:
            raise ValueError("--execute requires the optional gradio_client package") from exc
        client = Client(args.space, token=os.environ.get(args.token_env) or None)
        if not args.api_name:
            print(client.view_api(all_endpoints=True, print_info=False))
        else:
            print(json.dumps(client.predict(*positional, api_name=args.api_name, **named), default=str))
    except (ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
