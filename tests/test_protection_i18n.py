"""Audit bundled locale completeness without network access or browser dependencies."""

import json
import re
from html.parser import HTMLParser
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parents[1] / "forgedan" / "protection" / "static"
LANGUAGES = {"en", "zh-CN", "zh-TW", "ja", "ko", "es", "fr", "de", "pt-BR"}


def _resources():
    script = (STATIC_DIR / "locales.js").read_text(encoding="utf-8")
    resources = json.loads(
        script.split("window.FORGEDAN_I18N = ", 1)[1].strip().removesuffix(";")
    )
    # Assurance and feedback register complete independent locale packs.
    for script_name in ("github.js", "feedback.js"):
        extension = (STATIC_DIR / script_name).read_text(encoding="utf-8")
        languages = json.loads(
            extension.split("const languages=", 1)[1].split(";", 1)[0]
        )
        phrases = json.loads(
            extension.split("const phrases=", 1)[1].split("];", 1)[0] + "]"
        )
        assert set(languages) == LANGUAGES
        for row in phrases:
            key, *translations = row
            assert len(translations) == len(languages) and all(
                isinstance(translation, str) and translation.strip()
                for translation in translations
            )
            for language, translation in zip(languages, translations):
                resources["ui"][language][key] = translation
    for language in languages:
        resources["ui"][language]["github"] = resources["ui"][language][
            "githubWorkspace"
        ]
    return resources


class _TranslationKeys(HTMLParser):
    def __init__(self):
        super().__init__()
        self.keys = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in (
                "data-i18n",
                "data-placeholder",
                "data-i18n-aria",
                "data-i18n-title",
            ):
                self.keys.add(value)


def test_all_ui_and_message_keys_are_translated():
    data = _resources()
    assert LANGUAGES <= set(data["languages"])
    assert set(data["languages"]) == set(data["ui"]) == set(data["messages"])
    for section in ("ui", "messages"):
        expected = set(data[section]["en"])
        for language in data["languages"]:
            translations = data[section][language]
            assert set(translations) == expected, language
            assert all(
                isinstance(value, str) and value.strip()
                for value in translations.values()
            )
    for code in (
        "wait_for_evidence",
        "review_existing_result",
        "review_local_alternative",
        "resolve_checks",
    ):
        for language in data["languages"]:
            assert data["messages"][language][code] != code


def test_all_declared_interface_keys_exist():
    parser = _TranslationKeys()
    parser.feed((STATIC_DIR / "index.html").read_text(encoding="utf-8"))
    keys = parser.keys
    for script in ("app.js", "developer.js", "github.js", "feedback.js", "platform.js"):
        keys.update(
            re.findall(
                r'\btr\("([^"]+)"\)', (STATIC_DIR / script).read_text(encoding="utf-8")
            )
        )
    assert keys <= set(_resources()["ui"]["en"])


def test_claim_attribution_interface_and_diagnostics_are_localized():
    resources = _resources()
    for language in LANGUAGES:
        for key in ("claimSource", "claimSourcesDoc"):
            assert resources["ui"][language][key].strip()
        for key in (
            "The task policy requires a source attribution for this claim.",
            "The attributed source is not allowed by the task policy.",
            "No current eligible observation from the attributed source.",
            "Current evidence from the attributed source supports the claim.",
        ):
            assert resources["messages"][language][key].strip()
            if language != "en":
                assert resources["messages"][language][key] != key


def test_recovery_binding_interface_and_diagnostics_are_localized():
    resources = _resources()
    for language in LANGUAGES:
        for key in ("recoveryEffectEvidence", "recoveryEvidenceDoc"):
            assert resources["ui"][language][key].strip()
        for key in (
            "Current effect evidence contradicts the reported recovery effect.",
            "A current effect evidence reference is required.",
            "No current eligible observation matches the recovery effect reference.",
            "Current recovery effect evidence is conflicting or inconclusive.",
        ):
            assert resources["messages"][language][key].strip()
            if language != "en":
                assert resources["messages"][language][key] != key


def test_language_resource_loaded_before_interface():
    source = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert source.index('src="/static/locales.js"') < source.index(
        'src="/static/app.js"'
    )
    assert source.index('src="/static/github.js"') < source.index(
        'src="/static/feedback.js"'
    )
