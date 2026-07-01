"""Small, side-effect-free profile command router for gateway messages.

This module only parses reserved profile-routing slash commands.  It does not
start agents, touch configuration, read secrets, or mutate gateway state.  The
GatewayRunner integration (added separately) is responsible for applying a
match to a MessageEvent.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class ProfileRoute:
    """Static definition for one reserved profile route."""

    command: str
    profile: str
    label: str
    description: str
    empty_help: str
    prepend_context: str | None = None


@dataclass(frozen=True)
class ProfileRouteMatch:
    """Parsed result for a profile-routing command."""

    command: str
    profile: str
    label: str
    user_text: str
    rewritten_text: str
    empty: bool
    empty_help: str
    route: ProfileRoute


YOUTUBE_CONTEXT = (
    "YouTube-Kontext: Starte jetzt den YouTube-/Transcript-Workflow für den "
    "angegebenen Link oder Videohinweis. Lade den youtube-content Skill, rufe "
    "falls möglich ein Transcript ab und antworte im Standardformat für Sven. "
    "Gib kein vollständiges Transcript aus. Wenn kein Transcript verfügbar ist, "
    "sage das ehrlich und halluziniere nicht aus Titel/Beschreibung. Antworte "
    "in Telegram kurz und strukturiert. Gib keine Finanzberatung, keine "
    "Trading-Signale und speichere nichts in Obsidian ohne Freigabe."
)

YOUTUBE_SAVE_CONFIRM_CONTEXT = (
    "YouTube-Speicherbestätigung: Dies ist eine explizite Bestätigung für "
    "eine bereits vorbereitete YouTube-Obsidian-Notiz im Research-Profil. "
    "Speichere nur, wenn im aktuellen Research-Kontext eine passende "
    "vorbereitete Notiz existiert. Prüfe die angegebene Video-ID gegen die "
    "vorbereitete Notiz. Wenn keine passende vorbereitete Notiz existiert, "
    "schreibe keine Datei und sage, dass keine vorbereitete Notiz gefunden "
    "wurde. Speichere keine vollständigen Transcripts, überschreibe keine "
    "bestehenden Dateien, gib keine Finanzberatung und keine Trading-Signale. "
    "Wenn der Zielordner fehlt, lege ihn nur an, wenn genau dieser Zielordner "
    "zuvor in der Vorschau genannt wurde."
)


PROFILE_ROUTES: Mapping[str, ProfileRoute] = {
    "trading": ProfileRoute(
        command="trading",
        profile="trading",
        label="Trading",
        description="Trading, Märkte, NQ1!, Setups und Risikohinweise.",
        empty_help=(
            "[Trading]\n"
            "Bitte schreibe direkt dazu, was ich im Trading-Profil prüfen soll.\n\n"
            "Beispiel:\n/trading Analysiere NQ1! für die NY AM Session."
        ),
    ),
    "research": ProfileRoute(
        command="research",
        profile="research",
        label="Research",
        description="Recherche, Quellen, Zusammenfassungen und Themenanalyse.",
        empty_help=(
            "[Research]\n"
            "Bitte schreibe direkt dazu, was ich recherchieren soll.\n\n"
            "Beispiel:\n/research Finde aktuelle Informationen zu ..."
        ),
    ),
    "youtube": ProfileRoute(
        command="youtube",
        profile="research",
        label="YouTube",
        description="YouTube-Workflow im Research-Profil.",
        empty_help=(
            "[YouTube]\n"
            "Bitte sende einen YouTube-Link oder eine konkrete YouTube-Aufgabe.\n\n"
            "Beispiel:\n/youtube https://youtu.be/abc bitte zusammenfassen."
        ),
        prepend_context=YOUTUBE_CONTEXT,
    ),
    "youtube-save-confirm": ProfileRoute(
        command="youtube-save-confirm",
        profile="research",
        label="YouTube Save Confirm",
        description="Bestätigt eine vorbereitete YouTube-Obsidian-Speicherung im Research-Profil.",
        empty_help=(
            "[YouTube Save Confirm]\n"
            "Bitte sende die Video-ID der vorbereiteten YouTube-Notiz.\n\n"
            "Beispiel:\n/youtube_save_confirm fH2fcWvUuXQ"
        ),
        prepend_context=YOUTUBE_SAVE_CONFIRM_CONTEXT,
    ),
    "code": ProfileRoute(
        command="code",
        profile="coding",
        label="Code",
        description="Softwareentwicklung, Debugging und lokale Projekte.",
        empty_help=(
            "[Code]\n"
            "Bitte schreibe direkt dazu, was ich im Coding-Profil tun soll.\n\n"
            "Beispiel:\n/code Prüfe Projekt X auf Fehler."
        ),
    ),
    "office": ProfileRoute(
        command="office",
        profile="office",
        label="Office",
        description="Office, Dokumente, Tabellen, E-Mails und Organisation.",
        empty_help=(
            "[Office]\n"
            "Bitte schreibe direkt dazu, was ich im Office-Profil erledigen soll.\n\n"
            "Beispiel:\n/office Erstelle einen kurzen Textentwurf."
        ),
    ),
    "wiki": ProfileRoute(
        command="wiki",
        profile="obsidian",
        label="Wiki",
        description="Obsidian-Wiki, Dokumentation, Notizen und Wissenspflege.",
        empty_help=(
            "[Wiki]\n"
            "Bitte schreibe direkt dazu, was ich im Wiki prüfen oder dokumentieren soll.\n\n"
            "Beispiel:\n/wiki Notiz zu Projekt X suchen."
        ),
    ),
}


PROFILE_ROUTE_ALIASES: Mapping[str, str] = {
    # Telegram Bot API command names allow lowercase letters, digits, and
    # underscores, but not hyphens. Keep the internal/canonical route name
    # stable while accepting Telegram's safe spelling.
    "youtube_save_confirm": "youtube-save-confirm",
}


def _split_command_and_rest(text: str) -> tuple[str, str] | None:
    """Return normalized slash command and remainder, or None for non-commands.

    Telegram group commands can arrive as ``/command@BotName``.  The mention is
    stripped before route lookup.  Only the first token is treated as command;
    the rest is preserved as user text with surrounding whitespace removed.
    """

    stripped = (text or "").strip()
    if not stripped.startswith("/"):
        return None

    first, sep, rest = stripped.partition(" ")
    command = first[1:].split("@", 1)[0].strip().lower()
    if not command:
        return None
    return command, rest.strip() if sep else ""


def match_profile_route(text: str) -> ProfileRouteMatch | None:
    """Parse a reserved profile-routing command from *text*.

    Returns ``None`` for all non-router input, including existing Hermes slash
    commands such as ``/help``, ``/new``, ``/approve`` or unknown commands like
    ``/foo``.  The router is intentionally allowlist-only.
    """

    parsed = _split_command_and_rest(text)
    if parsed is None:
        return None

    command, user_text = parsed
    canonical_command = PROFILE_ROUTE_ALIASES.get(command, command)
    route = PROFILE_ROUTES.get(canonical_command)
    if route is None:
        return None

    empty = not bool(user_text)
    if route.prepend_context and user_text:
        rewritten_text = f"{route.prepend_context}\n\n{user_text}"
    else:
        rewritten_text = user_text

    return ProfileRouteMatch(
        command=route.command,
        profile=route.profile,
        label=route.label,
        user_text=user_text,
        rewritten_text=rewritten_text,
        empty=empty,
        empty_help=route.empty_help,
        route=route,
    )


__all__ = [
    "PROFILE_ROUTES",
    "PROFILE_ROUTE_ALIASES",
    "ProfileRoute",
    "ProfileRouteMatch",
    "YOUTUBE_CONTEXT",
    "YOUTUBE_SAVE_CONFIRM_CONTEXT",
    "match_profile_route",
]
