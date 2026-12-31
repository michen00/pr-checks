"""The rules a pull request title or a commit subject line is checked against.

A pull request title becomes the subject of its squash commit, so a title answers
to the same rules as a commit subject. Each rule runs on its own: a caller may skip
any of them, and a rule the line breaks does not keep the others from running.
"""

from __future__ import annotations

__all__ = (
    'CONVENTIONAL_TYPES',
    'SUBJECT_MAX_DEFAULT',
    'Rule',
    'check_subject',
    'max_length_argument',
    'parse_max_length',
    'parse_rules',
    'rules_argument',
    'unchecked_note',
)

import argparse
import re
from enum import StrEnum, auto
from typing import TYPE_CHECKING, NamedTuple

from .findings import Findings

if TYPE_CHECKING:
    from collections.abc import Callable, Collection


class Rule(StrEnum):
    """A rule a subject line is checked against, by the name a caller skips it by."""

    CONVENTIONAL = auto()
    """Conventional Commit form: a known type, an optional scope and `!`, then `: `."""
    LENGTH = auto()
    """At most the maximum number of characters."""
    PERIOD = auto()
    """No period at the end."""
    LOWERCASE = auto()
    """No capital letter at the start of the description's first word."""
    IMPERATIVE = auto()
    """A warning on a first word that reads as past tense, third person or -ing."""


CONVENTIONAL_TYPES = (
    'feat',
    'fix',
    'docs',
    'style',
    'refactor',
    'perf',
    'test',
    'build',
    'ci',
    'chore',
    'revert',
)
"""The types a subject may open with."""

# A scope may hold any text but a closing parenthesis, spaces and capitals included.
_CONVENTIONAL = re.compile(
    r'^(?:' + '|'.join(CONVENTIONAL_TYPES) + r')'
    r'(?:\([^)]+\))?!?: (?=.*\S)(?P<subject>.+)$'
)

SUBJECT_MAX_DEFAULT = 50
"""The most characters a subject line may have unless the caller sets another number.

git-commit(1) asks for "a single short (no more than 50 characters) line".
"""

# `false` is among them because a YAML boolean false reaches an action as 'false'.
_UNCHECKED = frozenset({'off', 'none', 'false'})

_NON_IMPERATIVE = frozenset(
    {
        'added',
        'adds',
        'fixed',
        'fixes',
        'updated',
        'updates',
        'removed',
        'removes',
        'changed',
        'changes',
        'refactored',
        'renamed',
        'moved',
        'deleted',
        'created',
        'implemented',
        'introduced',
        'bumped',
        'merged',
    }
)

_PLAN_ID = re.compile(r'\b(?:F\d+|S\d+|Phase\s*\d+|Slice(?:\s+\w+|\d\w*))\b')

_TICKET_KEY = re.compile(r'^\[[A-Z][A-Z0-9]*-[0-9]+\]\s+')

# GitHub appends ' (#N)' to a squash commit's subject. The author did not type it.
_SQUASH_SUFFIX = re.compile(r' \(#\d+\)$')

_RULE_SEPARATOR = re.compile(r'[\s,]+')


class _Prefix(NamedTuple):
    """Where a line's `type(scope)!` would be, whether or not the line has one.

    Found by scanning rather than by a regex, so that it runs in one pass on any
    text a pull request's author can write.

    Attributes:
        kind: What comes before the first parenthesis, `!`, colon or whitespace.
        scope: The parenthesized text right after the type, or None.
        end: Where the type, the scope and a `!` after them end.
    """

    kind: str
    scope: str | None
    end: int


def _prefix(text: str) -> _Prefix:
    """Return where the line's `type(scope)!` would be."""
    end = next(
        (i for i, char in enumerate(text) if char in '(!:' or char.isspace()),
        len(text),
    )
    kind, scope = text[:end], None
    if text.startswith('(', end) and (close := text.find(')', end)) != -1:
        scope, end = text[end : close + 1], close + 1
    if text.startswith('!', end):
        end += 1
    return _Prefix(kind, scope, end)


class _Line(NamedTuple):
    """A subject line, split into the parts the rules read.

    Attributes:
        text: The line as given.
        description: What follows a `type(scope): ` prefix, or the whole line when
            it has none, without the spaces before it. Any word serves as the type
            here, so the case and mood rules read past a prefix whether the
            Conventional Commit rule runs or not.
        first_word: The description's first word, read past a `[KEY-123] ` ticket
            key.
        length: The characters counted against the maximum.
        max_length: The maximum; None leaves the length unchecked.
    """

    text: str
    description: str
    first_word: str
    length: int
    max_length: int | None


def _split(text: str, *, max_length: int | None, allow_squash_suffix: bool) -> _Line:
    """Split a subject line into the parts the rules read."""
    typed = text.lstrip()
    prefix = _prefix(typed)
    rest = typed[prefix.end :]
    description = rest[2:].lstrip() if prefix.kind and rest.startswith(': ') else typed
    first_word = _TICKET_KEY.sub('', description, count=1).partition(' ')[0]
    measured = _SQUASH_SUFFIX.sub('', text, count=1) if allow_squash_suffix else text
    return _Line(text, description, first_word, len(measured), max_length)


def _form_problem(line: _Line) -> str | None:
    """Say which part of the line breaks the Conventional Commit form, if one does."""
    if _CONVENTIONAL.match(line.text):
        return None
    kind, scope, end = _prefix(line.text)
    head, rest = line.text[:end], line.text[end:]
    if kind not in CONVENTIONAL_TYPES:
        if kind.lower() in CONVENTIONAL_TYPES:
            problem = f"the type '{kind}' must be lowercase"
        elif ':' in line.text:
            problem = f"'{kind}' is not a type (types: {', '.join(CONVENTIONAL_TYPES)})"
        else:
            problem = "there is no 'type: ' prefix"
    elif scope == '()':
        problem = 'the scope must not be empty'
    elif rest.startswith(': '):
        problem = f"nothing follows '{head}: '"
    else:
        problem = f"'{head}' must be followed by ': ' (a colon, then a space)"
    return f"not Conventional Commit form 'type(scope): subject', because {problem}"


def _length_problem(line: _Line) -> str | None:
    """Say by how much the line runs over the maximum, if it does."""
    if line.max_length is None or line.length <= line.max_length:
        return None
    return (
        f'{line.length} chars exceeds hard max {line.max_length}; '
        f'cut at least {line.length - line.max_length}'
    )


def _period_problem(line: _Line) -> str | None:
    """Say that the line ends with a period, if it does."""
    return 'must not end with a period' if line.text.rstrip().endswith('.') else None


def _case_problem(line: _Line) -> str | None:
    """Say that the first word opens on a capital, if it does."""
    if not line.first_word[:1].isupper():
        return None
    return (
        f"subject must start lowercase ('{line.first_word}'); if that word is a name "
        'or an acronym, open on another word'
    )


def _mood_problem(line: _Line) -> str | None:
    """Say that the first word may not be imperative, if it reads as another mood.

    A past-tense or third-person word is one of a fixed list. A gerund ends in -ing
    with a vowel before the ending, which matches adding but not bring or string.

    Returns:
        The problem, or None if the word reads as neither.
    """
    word = line.first_word.lower()
    gerund = word.endswith('ing') and any(letter in 'aeiouy' for letter in word[:-3])
    if word not in _NON_IMPERATIVE and not gerund:
        return None
    return f"subject may not be imperative ('{line.first_word}')"


_ERROR_RULES: tuple[tuple[Rule, Callable[[_Line], str | None]], ...] = (
    (Rule.CONVENTIONAL, _form_problem),
    (Rule.LENGTH, _length_problem),
    (Rule.PERIOD, _period_problem),
    (Rule.LOWERCASE, _case_problem),
)
"""The rules whose problems block, in the order their errors are reported."""

_WARNING_RULES: tuple[tuple[Rule, Callable[[_Line], str | None]], ...] = (
    (Rule.IMPERATIVE, _mood_problem),
)
"""The rules whose problems advise, because each is a judgment."""


def parse_max_length(setting: int | str) -> int | None:
    """Parse a positive whole number, or `off`, `none` or `false` in any case as None.

    Returns:
        The number, or None for no limit.

    Raises:
        ValueError: The setting is neither a positive whole number nor `off`.
    """
    text = str(setting).strip()
    if text.lower() in _UNCHECKED:
        return None
    if text.isdigit() and int(text) > 0:
        return int(text)
    message = f'expected a positive whole number or off, not {setting!r}'
    raise ValueError(message)


def max_length_argument(text: str) -> int | None:
    """Parse a `--max-length` value for argparse.

    Returns:
        The number, or None for no limit.

    Raises:
        argparse.ArgumentTypeError: parse_max_length rejects the value.
    """
    try:
        return parse_max_length(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def parse_rules(setting: str) -> frozenset[Rule]:
    """Parse rule names, in any case, separated by spaces, commas or newlines.

    An empty setting names no rule.

    Returns:
        The rules named.

    Raises:
        ValueError: A name is not a rule's.
    """
    names = [name for name in _RULE_SEPARATOR.split(setting.lower()) if name]
    known = {rule.value for rule in Rule}
    if unknown := [name for name in names if name not in known]:
        noun = 'rule' if len(unknown) == 1 else 'rules'
        listed = ', '.join(repr(name) for name in unknown)
        message = f'unknown {noun} {listed}; the rules are {", ".join(Rule)}'
        raise ValueError(message)
    return frozenset(Rule(name) for name in names)


def rules_argument(text: str) -> frozenset[Rule]:
    """Parse a list of rules to skip for argparse.

    Returns:
        The rules named.

    Raises:
        argparse.ArgumentTypeError: parse_rules rejects the value.
    """
    try:
        return parse_rules(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def unchecked_note(skip: Collection[Rule], max_length: int | None) -> str:
    """Return what a passing verdict adds to name the rules that did not run.

    No maximum leaves the length unchecked as skipping it does. The note is empty
    when every rule ran, and reads `, length not checked` when only the length did
    not.
    """
    names = [
        rule.value
        for rule in Rule
        if rule in skip or (rule is Rule.LENGTH and max_length is None)
    ]
    if not names:
        return ''
    listed = names[0] if len(names) == 1 else f'{", ".join(names[:-1])} and {names[-1]}'
    return f', {listed} not checked'


def check_subject(  # noqa: PLR0913 -- keyword-only options, named only when set
    subject_line: str,
    *,
    label: str = 'subject',
    max_length: int | None = SUBJECT_MAX_DEFAULT,
    skip: Collection[Rule] = (),
    allow_squash_suffix: bool = False,
    warn_plan_ids: bool = False,
) -> Findings:
    """Check one subject line against every rule `skip` does not name.

    Each rule runs whatever the others find, so a line that breaks the Conventional
    Commit form is still checked for its length, its final period and its first
    word.

    Args:
        subject_line: The title or the commit subject.
        label: The name each finding opens with, such as `title`.
        max_length: The most characters the line may have; None leaves the length
            unchecked, as skipping `Rule.LENGTH` does.
        skip: The rules not to run.
        allow_squash_suffix: Do not count a trailing ` (#N)`, which GitHub appends
            to a squash commit's subject.
        warn_plan_ids: Warn on an identifier such as `Phase 2`, `Slice 1a`, `S3` or
            `F1`. The pattern also matches names such as Amazon S3.

    Returns:
        The errors and warnings found.
    """
    line = _split(
        subject_line, max_length=max_length, allow_squash_suffix=allow_squash_suffix
    )
    found = Findings()
    for findings, rules in (
        (found.errors, _ERROR_RULES),
        (found.warnings, _WARNING_RULES),
    ):
        findings.extend(
            f'{label}: {problem}'
            for rule, problem_of in rules
            if rule not in skip and (problem := problem_of(line)) is not None
        )
    if warn_plan_ids and _PLAN_ID.search(line.description):
        found.warnings.append(
            f'{label}: contains a plan identifier; keep it out of the subject'
        )
    return found
