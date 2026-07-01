"""Unit tests for the isolated Telegram profile-router parser."""

from gateway.profile_router import PROFILE_ROUTES, match_profile_route


ROUTE_CASES = {
    "/trading NQ1 analysieren": ("trading", "trading", "Trading", "NQ1 analysieren"),
    "/research Thema": ("research", "research", "Research", "Thema"),
    "/youtube https://youtu.be/abc zusammenfassen": (
        "youtube",
        "research",
        "YouTube",
        "https://youtu.be/abc zusammenfassen",
    ),
    "/youtube-save-confirm fH2fcWvUuXQ": (
        "youtube-save-confirm",
        "research",
        "YouTube Save Confirm",
        "fH2fcWvUuXQ",
    ),
    "/code Projekt prüfen": ("code", "coding", "Code", "Projekt prüfen"),
    "/office Text erstellen": ("office", "office", "Office", "Text erstellen"),
    "/wiki Notiz suchen": ("wiki", "obsidian", "Wiki", "Notiz suchen"),
}


def test_all_routes_match_expected_profile_label_and_text():
    for text, (command, profile, label, user_text) in ROUTE_CASES.items():
        match = match_profile_route(text)

        assert match is not None
        assert match.command == command
        assert match.profile == profile
        assert match.label == label
        assert match.user_text == user_text
        assert match.empty is False


def test_rest_text_extraction_preserves_user_instruction():
    match = match_profile_route("/trading NQ1 analysieren")

    assert match is not None
    assert match.command == "trading"
    assert match.profile == "trading"
    assert match.label == "Trading"
    assert match.user_text == "NQ1 analysieren"
    assert match.rewritten_text == "NQ1 analysieren"
    assert match.empty is False


def test_telegram_bot_mention_is_stripped_from_command():
    match = match_profile_route("/trading@BotName NQ1 analysieren")

    assert match is not None
    assert match.command == "trading"
    assert match.profile == "trading"
    assert match.label == "Trading"
    assert match.user_text == "NQ1 analysieren"


def test_empty_commands_are_recognized_with_help_text():
    for command, route in PROFILE_ROUTES.items():
        match = match_profile_route(f"/{command}")

        assert match is not None
        assert match.command == command
        assert match.profile == route.profile
        assert match.label == route.label
        assert match.user_text == ""
        assert match.rewritten_text == ""
        assert match.empty is True
        assert route.label in match.empty_help
        if command == "youtube-save-confirm":
            assert "/youtube_save_confirm" in match.empty_help
        else:
            assert f"/{command}" in match.empty_help


def test_unknown_commands_and_plain_confirm_text_are_not_captured():
    for text in [
        "/foo",
        "/bar something",
        "/unknown@BotName text",
        "plain text",
        "ja speichern",
    ]:
        assert match_profile_route(text) is None


def test_existing_hermes_builtins_are_not_captured():
    builtins = [
        "/help",
        "/new",
        "/stop",
        "/approve",
        "/deny",
        "/commands",
        "/status",
        "/model",
    ]

    for text in builtins:
        assert match_profile_route(text) is None


def test_youtube_routes_to_research_and_starts_transcript_workflow():
    match = match_profile_route("/youtube https://youtu.be/abc zusammenfassen")

    assert match is not None
    assert match.command == "youtube"
    assert match.profile == "research"
    assert match.label == "YouTube"
    assert match.user_text == "https://youtu.be/abc zusammenfassen"
    assert "YouTube-Kontext" in match.rewritten_text
    assert "https://youtu.be/abc zusammenfassen" in match.rewritten_text
    assert "Löse hier noch keine Recherche aus" not in match.rewritten_text
    assert "Starte jetzt den YouTube-/Transcript-Workflow" in match.rewritten_text
    assert "youtube-content Skill" in match.rewritten_text
    assert "Transcript" in match.rewritten_text
    assert "Standardformat für Sven" in match.rewritten_text
    assert "Gib kein vollständiges Transcript aus" in match.rewritten_text


def test_youtube_save_confirm_routes_to_research_and_preserves_video_id():
    cases = [
        "/youtube_save_confirm fH2fcWvUuXQ",
        "/youtube_save_confirm@BotName fH2fcWvUuXQ",
        "/youtube-save-confirm fH2fcWvUuXQ",
    ]

    for text in cases:
        match = match_profile_route(text)

        assert match is not None
        assert match.command == "youtube-save-confirm"
        assert match.profile == "research"
        assert match.label == "YouTube Save Confirm"
        assert match.user_text == "fH2fcWvUuXQ"
        assert "YouTube-Speicherbestätigung" in match.rewritten_text
        assert "bereits vorbereitete YouTube-Obsidian-Notiz" in match.rewritten_text
        assert "Prüfe die angegebene Video-ID" in match.rewritten_text
        assert "fH2fcWvUuXQ" in match.rewritten_text
        assert "Speichere keine vollständigen Transcripts" in match.rewritten_text
        assert "überschreibe keine bestehenden Dateien" in match.rewritten_text


def test_control_commands_remain_unrouted_for_profile_router():
    for text in ["/approve", "/deny", "/stop"]:
        assert match_profile_route(text) is None


def test_wiki_routes_to_obsidian():
    match = match_profile_route("/wiki Notiz suchen")

    assert match is not None
    assert match.profile == "obsidian"
    assert match.label == "Wiki"


def test_route_table_contains_no_duplicate_commands():
    keys = list(PROFILE_ROUTES.keys())
    route_commands = [route.command for route in PROFILE_ROUTES.values()]

    assert len(keys) == len(set(keys))
    assert len(route_commands) == len(set(route_commands))
    assert set(keys) == set(route_commands)
