#!/usr/bin/env python3
"""Resolve a model line against a host catalog (VHS-123).

Usage:
    resolve_model.py --catalog PATH (--value TEXT | --default)

The script does not read a settings file and does not name a host. The
session writes the catalog from the model list the host already gave it.

Exit 0 prints four lines and nothing else:
    model: <id>
    family: <stem>
    effort: <token>|none
    warning: <text>|none

Exit 1 prints one stderr line and no stdout: no match, rejected name,
cannot be reached, provider default not visible, host default not visible,
family unresolved, or tie: followed by every tied id, sorted.

Exit 2 prints one stderr line rejected name for a usage error or a catalog
that is not the documented shape.

Stdlib only. No network.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_ASCII_WS = re.compile(r"[ \t\n\r\f\v]+")
_NON_ALNUM = re.compile(r"[^A-Za-z0-9]+")
_DIGITS = re.compile(r"[0-9]+")
_ONLY_DIGITS = re.compile(r"^[0-9]+$")


class _Fail(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _split_ascii(value: str) -> list[str]:
    text = value.strip(" \t\n\r\f\v")
    if not text:
        return []
    return [part for part in _ASCII_WS.split(text) if part]


def _segments(model_id: str) -> list[str]:
    return [part for part in _NON_ALNUM.split(model_id) if part]


def _version(model_id: str) -> tuple[int, ...]:
    return tuple(int(run) for run in _DIGITS.findall(model_id))


def _cmp_version(left: tuple[int, ...], right: tuple[int, ...]) -> int:
    width = max(len(left), len(right))
    for i in range(width):
        a = left[i] if i < len(left) else 0
        b = right[i] if i < len(right) else 0
        if a != b:
            return 1 if a > b else -1
    return 0


def _has_ascii_digit(text: str) -> bool:
    return any("0" <= ch <= "9" for ch in text)


def _load_catalog(path: str) -> dict:
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise _Fail(2, "rejected name")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise _Fail(2, "rejected name")
    if not isinstance(data, dict):
        raise _Fail(2, "rejected name")
    providers = data.get("providers")
    if not isinstance(providers, list):
        raise _Fail(2, "rejected name")
    if "sessionDefault" in data and not isinstance(data["sessionDefault"], str):
        raise _Fail(2, "rejected name")
    cleaned = []
    for provider in providers:
        if not isinstance(provider, dict):
            raise _Fail(2, "rejected name")
        pid = provider.get("id")
        models = provider.get("models")
        can_run = provider.get("canRun")
        if not isinstance(pid, str) or not pid:
            raise _Fail(2, "rejected name")
        if not isinstance(models, list):
            raise _Fail(2, "rejected name")
        if not isinstance(can_run, bool):
            raise _Fail(2, "rejected name")
        if "defaultModel" in provider and not isinstance(provider["defaultModel"], str):
            raise _Fail(2, "rejected name")
        cleaned_models = []
        for model in models:
            if not isinstance(model, dict):
                raise _Fail(2, "rejected name")
            mid = model.get("id")
            effort = model.get("effort")
            if not isinstance(mid, str) or not mid:
                raise _Fail(2, "rejected name")
            if not isinstance(effort, list):
                raise _Fail(2, "rejected name")
            if any(not isinstance(item, str) for item in effort):
                raise _Fail(2, "rejected name")
            cleaned_models.append({"id": mid, "effort": list(effort)})
        entry = {"id": pid, "canRun": can_run, "models": cleaned_models}
        if "defaultModel" in provider:
            entry["defaultModel"] = provider["defaultModel"]
        cleaned.append(entry)
    catalog = {"providers": cleaned}
    if "sessionDefault" in data:
        catalog["sessionDefault"] = data["sessionDefault"]
    return catalog


def _effort_vocab(catalog: dict) -> set[str]:
    vocab: set[str] = set()
    for provider in catalog["providers"]:
        for model in provider["models"]:
            vocab.update(model["effort"])
    return vocab


def _provider_ids(catalog: dict) -> set[str]:
    return {provider["id"] for provider in catalog["providers"]}


def _find_provider(catalog: dict, pid: str) -> dict | None:
    for provider in catalog["providers"]:
        if provider["id"] == pid:
            return provider
    return None


def _listed(catalog: dict, model_id: str) -> list[tuple[dict, dict]]:
    found = []
    for provider in catalog["providers"]:
        for model in provider["models"]:
            if model["id"] == model_id:
                found.append((provider, model))
    return found


def _model_on(provider: dict, model_id: str) -> dict | None:
    for model in provider["models"]:
        if model["id"] == model_id:
            return model
    return None


def _stem_matches(model_id: str, stem: str) -> bool:
    needle = stem.lower()
    return any(part.lower() == needle for part in _segments(model_id))


def _line_stem_on_can_run(catalog: dict, token: str) -> bool:
    if _has_ascii_digit(token):
        return False
    for provider in catalog["providers"]:
        if not provider["canRun"]:
            continue
        for model in provider["models"]:
            if _stem_matches(model["id"], token):
                return True
    return False


def _family(catalog: dict, model_id: str) -> str:
    parts = _segments(model_id)
    remaining = [part for part in parts if not _ONLY_DIGITS.match(part)]
    provider_ids = {pid.lower() for pid in _provider_ids(catalog)}
    index = 0
    while index < len(remaining):
        if remaining[index].lower() in provider_ids and len(remaining) > 1:
            del remaining[index]
            continue
        index += 1
    if not remaining:
        raise _Fail(1, "family unresolved")
    return remaining[0].lower()


def _apply_effort(effort_list: list[str] | None, requested: str) -> tuple[str, str]:
    if requested == "none":
        return "none", "none"
    if effort_list is None:
        return requested, "none"
    if not effort_list:
        return "none", "effort ignored"
    if requested not in effort_list:
        raise _Fail(1, "rejected name")
    return requested, "none"


def _emit(catalog: dict, model_id: str, effort_list: list[str] | None,
          requested: str, warning: str) -> tuple[str, str, str, str]:
    effort, effort_warning = _apply_effort(effort_list, requested)
    if warning == "none":
        warning = effort_warning
    family = _family(catalog, model_id)
    return model_id, family, effort, warning


def _prefix_and_rest(catalog: dict, tokens: list[str]) -> tuple[str | None, list[str]]:
    if len(tokens) >= 2 and tokens[0] in _provider_ids(catalog):
        return tokens[0], tokens[1:]
    return None, tokens


def _resolve_pin(catalog: dict, model_text: str, requested: str):
    tokens = _split_ascii(model_text)
    prefix, rest = _prefix_and_rest(catalog, tokens)
    if prefix is not None and len(rest) == 1:
        provider = _find_provider(catalog, prefix)
        model = _model_on(provider, rest[0]) if provider else None
        if model is not None:
            if not provider["canRun"]:
                raise _Fail(1, "cannot be reached")
            return _emit(catalog, model["id"], model["effort"], requested, "none")
        return None
    if len(tokens) == 1:
        listed = _listed(catalog, tokens[0])
        if not listed:
            return None
        reachable = [(p, m) for p, m in listed if p["canRun"]]
        if len(listed) > 1:
            if len(reachable) > 1:
                ids = sorted({p["id"] for p, _ in reachable})
                raise _Fail(1, "tie: " + " ".join(ids))
            if len(reachable) == 0:
                raise _Fail(1, "cannot be reached")
            provider, model = reachable[0]
            return _emit(catalog, model["id"], model["effort"], requested, "none")
        provider, model = listed[0]
        if not provider["canRun"]:
            raise _Fail(1, "cannot be reached")
        return _emit(catalog, model["id"], model["effort"], requested, "none")
    return None


def _resolve_stale(catalog: dict, model_text: str, requested: str):
    tokens = _split_ascii(model_text)
    prefix, rest = _prefix_and_rest(catalog, tokens)
    selector_tokens = rest if prefix is not None else tokens
    selector = " ".join(selector_tokens)
    if not _has_ascii_digit(selector):
        return None
    if _listed(catalog, selector):
        return None
    if prefix is not None:
        provider = _find_provider(catalog, prefix)
        if provider is not None and not provider["canRun"]:
            raise _Fail(1, "cannot be reached")
    return _emit(catalog, selector, None, requested, "not listed as current")


def _resolve_bare_provider(catalog: dict, model_text: str, requested: str):
    tokens = _split_ascii(model_text)
    if len(tokens) != 1:
        return None
    token = tokens[0]
    if _has_ascii_digit(token):
        return None
    provider = _find_provider(catalog, token)
    if provider is None:
        return None
    if _line_stem_on_can_run(catalog, token):
        return None
    if not provider["canRun"]:
        raise _Fail(1, "cannot be reached")
    default = provider.get("defaultModel")
    if not default or _model_on(provider, default) is None:
        raise _Fail(1, "provider default not visible")
    model = _model_on(provider, default)
    return _emit(catalog, model["id"], model["effort"], requested, "none")


def _resolve_line(catalog: dict, model_text: str, requested: str):
    tokens = _split_ascii(model_text)
    prefix, rest = _prefix_and_rest(catalog, tokens)
    if prefix is None:
        if len(tokens) != 1:
            return None
        stem = tokens[0]
        search = catalog["providers"]
    else:
        if len(rest) != 1:
            return None
        stem = rest[0]
        provider = _find_provider(catalog, prefix)
        search = [provider] if provider is not None else []
    if _has_ascii_digit(stem):
        return None
    matches = []
    for provider in search:
        for model in provider["models"]:
            if _stem_matches(model["id"], stem):
                matches.append((provider, model))
    if not matches:
        if prefix is not None or len(tokens) == 1:
            raise _Fail(1, "no match")
        return None
    if all(not provider["canRun"] for provider, _ in matches):
        raise _Fail(1, "cannot be reached")
    reachable = [(p, m) for p, m in matches if p["canRun"]]
    best = None
    winners = []
    for provider, model in reachable:
        version = _version(model["id"])
        if best is None or _cmp_version(version, best) > 0:
            best = version
            winners = [(provider, model)]
        elif _cmp_version(version, best) == 0:
            winners.append((provider, model))
    ids = sorted({model["id"] for _, model in winners})
    if len(ids) > 1:
        raise _Fail(1, "tie: " + " ".join(ids))
    provider, model = winners[0]
    return _emit(catalog, model["id"], model["effort"], requested, "none")


def resolve_value(catalog: dict, value: str) -> tuple[str, str, str, str]:
    tokens = _split_ascii(value)
    if not tokens or len(tokens) >= 4:
        raise _Fail(1, "rejected name")
    vocab = _effort_vocab(catalog)
    if len(tokens) >= 2 and tokens[-1] in vocab:
        requested = tokens[-1]
        model_text = " ".join(tokens[:-1])
    else:
        requested = "none"
        model_text = " ".join(tokens)
    pinned = _resolve_pin(catalog, model_text, requested)
    if pinned is not None:
        return pinned
    stale = _resolve_stale(catalog, model_text, requested)
    if stale is not None:
        return stale
    bare = _resolve_bare_provider(catalog, model_text, requested)
    if bare is not None:
        return bare
    line = _resolve_line(catalog, model_text, requested)
    if line is not None:
        return line
    raise _Fail(1, "no match")


def resolve_default(catalog: dict) -> tuple[str, str, str, str]:
    default = catalog.get("sessionDefault")
    if not default:
        raise _Fail(1, "host default not visible")
    listed = _listed(catalog, default)
    reachable = [(p, m) for p, m in listed if p["canRun"]]
    if not reachable:
        raise _Fail(1, "host default not visible")
    model = reachable[0][1]
    return _emit(catalog, model["id"], model["effort"], "none", "none")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _Fail(2, "rejected name")


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="resolve_model.py", add_help=False)
    parser.add_argument("--catalog")
    parser.add_argument("--value")
    parser.add_argument("--default", action="store_true")
    return parser


def _run(argv: list[str]) -> int:
    parser = _parser()
    try:
        args, unknown = parser.parse_known_args(argv)
    except SystemExit:
        raise _Fail(2, "rejected name")
    if unknown or not args.catalog or (args.value is None and not args.default):
        raise _Fail(2, "rejected name")
    catalog = _load_catalog(args.catalog)
    if args.default:
        model, family, effort, warning = resolve_default(catalog)
    else:
        model, family, effort, warning = resolve_value(catalog, args.value)
    sys.stdout.write(
        "model: {}\nfamily: {}\neffort: {}\nwarning: {}\n".format(
            model, family, effort, warning))
    return 0


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", newline="\n")
        except (AttributeError, ValueError):
            pass
    try:
        return _run(argv)
    except _Fail as exc:
        sys.stderr.write(exc.message + "\n")
        return exc.code
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:  # noqa: BLE001
        sys.stderr.write(
            "unexpected failure: {}: {}\n".format(type(exc).__name__, exc))
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
