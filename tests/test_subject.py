"""Tests for the subject rules a title and a commit subject share."""

import argparse
import re
from collections.abc import Collection
from collections.abc import Set as AbstractSet

import pytest

from pr_checks.findings import Findings
from pr_checks.subject import (
    Rule,
    check_subject,
    max_length_argument,
    parse_max_length,
    parse_rules,
    rules_argument,
    unchecked_note,
)

__all__ = ()

# -- Usage: how a caller checks a subject and reads the result --


def test_a_well_formed_subject_is_clean() -> None:
    """Check a subject, then read the result.

    `ok` answers the question a caller acts on, whether anything blocks, while
    `errors` and `warnings` say what was found.
    """
    found = check_subject('feat: add config precedence')

    assert found.ok
    assert not found.errors
    assert not found.warnings


def test_a_subject_separates_what_blocks_from_what_advises() -> None:
    """One input can produce both kinds of finding.

    `added` is past tense, which is a judgment, so it is a warning and does not
    block. The trailing period is certain, so it is an error and blocks.
    """
    found = check_subject('feat: added a rule.')

    assert not found.ok
    assert found.errors == ['subject: must not end with a period']
    assert found.warnings == ["subject: subject may not be imperative ('added')"]


def test_a_caller_can_check_the_length_without_the_form() -> None:
    """Skip the rules a repository does not follow, and the others still run.

    A repository whose titles are plain sentences skips the Conventional Commit form
    and, because its titles open on a capital, the lowercase rule. The length and the
    final period are still checked.
    """
    plain = {Rule.CONVENTIONAL, Rule.LOWERCASE}

    assert check_subject('Guard the empty body', skip=plain).ok
    long_title = 'Guard the empty body against a missing descriptions'  # 51 chars
    assert check_subject(long_title, skip=plain).errors == [
        'subject: 51 chars exceeds hard max 50; cut at least 1'
    ]


def test_every_rule_runs_whatever_the_others_find() -> None:
    """A line that breaks the form is still checked for everything else.

    The author sees every problem at once rather than one per push.
    """
    found = check_subject('Added retries to the uploader.')

    assert found.errors == [
        (
            "subject: not Conventional Commit form 'type(scope): subject', because "
            "there is no 'type: ' prefix"
        ),
        'subject: must not end with a period',
        (
            "subject: subject must start lowercase ('Added'); if that word is a name "
            'or an acronym, open on another word'
        ),
    ]
    assert found.warnings == ["subject: subject may not be imperative ('Added')"]


# -- Errors: certain problems block --


@pytest.mark.parametrize(
    ('subject_line', 'problem'),
    (
        ('add config precedence', "there is no 'type: ' prefix"),
        ('feature: add config precedence', "'feature' is not a type"),
        ('Fix: add config precedence', "the type 'Fix' must be lowercase"),
        ('fix(): add config precedence', 'the scope must not be empty'),
        ('fix:add config precedence', "'fix' must be followed by ': '"),
        ('fix(api) add config precedence', "'fix(api)' must be followed by ': '"),
        ('fix(api add config precedence', "'fix' must be followed by ': '"),
        ('docs:add a guide', "'docs' must be followed by ': '"),
        ('fix: ', "nothing follows 'fix: '"),
    ),
)
def test_a_malformed_subject_names_the_part_that_breaks_the_form(
    subject_line: str, problem: str
) -> None:
    """The error says which part of the form is wrong, not only that the whole is."""
    found = check_subject(subject_line)
    assert not found.ok
    assert any(f', because {problem}' in e for e in found.errors)


def test_a_trailing_period_blocks() -> None:
    """A subject ending in a period blocks on that period."""
    assert check_subject('feat: add a rule.').errors == [
        'subject: must not end with a period'
    ]


@pytest.mark.parametrize(
    'subject',
    ('feat: Add a rule', 'fix: URL-encode the owner', 'feat: [PLT-12] Add a rule'),
)
def test_a_capitalized_subject_blocks(subject: str) -> None:
    """A capital blocks, after a ticket key too, and a capitalized verb included."""
    found = check_subject(subject)
    assert not found.ok
    assert any('must start lowercase' in error for error in found.errors)


def test_the_word_after_a_ticket_key_is_the_first_word() -> None:
    """The case and mood rules read past a leading ticket key."""
    assert check_subject('feat: [PLT-12] add a rule').ok
    found = check_subject('feat: [PLT-12] added a rule')
    assert found.warnings == ["subject: subject may not be imperative ('added')"]


@pytest.mark.parametrize(
    ('spaced', 'plain'),
    (
        ('fix:  Added a thing', 'fix: Added a thing'),
        ('fix: [PLT-12]  Added a thing', 'fix: [PLT-12] Added a thing'),
        ('fix: add a thing. ', 'fix: add a thing.'),
        ('fix:  add a thing ', 'fix: add a thing'),
        ('fix:  ', 'fix: '),
    ),
)
def test_extra_spaces_do_not_change_the_findings(spaced: str, plain: str) -> None:
    """GitHub keeps the spaces typed in a title, so each rule reads past them."""
    assert check_subject(spaced) == check_subject(plain)


@pytest.mark.parametrize('title', (' Added a thing', '  deps:  Added a thing'))
def test_a_leading_space_does_not_hide_the_first_word(title: str) -> None:
    """The case and mood rules read past it when the form rule does not run."""
    found = check_subject(title, skip={Rule.CONVENTIONAL})
    assert _rules_reported(found) == {Rule.LOWERCASE, Rule.IMPERATIVE}


def test_extra_spaces_count_toward_the_length() -> None:
    """The length is that of the title as typed."""
    found = check_subject('fix:  ' + 'a' * 45)
    assert found.errors == ['subject: 51 chars exceeds hard max 50; cut at least 1']


def test_scope_and_breaking_marker_parse() -> None:
    """A scoped, breaking-change subject parses cleanly."""
    found = check_subject('feat(api)!: drop legacy field')
    assert found.ok
    assert not found.warnings


@pytest.mark.parametrize(
    'scope', ('PR-check', 'API', 'pr check', 'Benchmark Literature')
)
def test_a_scope_may_hold_any_text_but_a_parenthesis(scope: str) -> None:
    """A scope may hold capitals and spaces, such as the title of a page it edits.

    The Conventional Commits specification does not treat its units as
    case-sensitive.
    """
    assert check_subject(f'docs({scope}): preserve a web UI edit').ok


# -- The maximum length --


@pytest.mark.parametrize(('length', 'expected_ok'), ((50, True), (51, False)))
def test_subject_length_boundary(length: int, *, expected_ok: bool) -> None:
    """A subject blocks past the maximum and not at it."""
    found = check_subject('feat: ' + 'a' * (length - 6))
    assert found.ok is expected_ok
    assert not found.warnings


def test_the_length_error_says_how_much_to_cut() -> None:
    """The error gives the length, the maximum and the number to cut."""
    assert check_subject('feat: ' + 'a' * 47, label='title').errors == [
        'title: 53 chars exceeds hard max 50; cut at least 3'
    ]


def test_the_caller_sets_the_maximum() -> None:
    """The maximum named in the error is the maximum that was applied."""
    subject = 'feat: ' + 'a' * 60  # 66 chars
    assert check_subject(subject, max_length=72).ok
    assert check_subject(subject, max_length=60).errors == [
        'subject: 66 chars exceeds hard max 60; cut at least 6'
    ]


def test_an_unchecked_length_keeps_every_other_rule() -> None:
    """With no maximum, a long subject passes and a trailing period still blocks."""
    assert check_subject('feat: ' + 'a' * 194, max_length=None).ok  # 200 chars
    assert check_subject('fix: guard the empty body.', max_length=None).errors == [
        'subject: must not end with a period'
    ]


@pytest.mark.parametrize(
    ('subject', 'errors'),
    (
        pytest.param('feat: ' + 'a' * 44 + ' (#22)', [], id='50 typed, suffixed'),
        pytest.param(
            'feat: ' + 'a' * 45 + ' (#22)',
            ['subject: 51 chars exceeds hard max 50; cut at least 1'],
            id='51 typed, suffixed',
        ),
        pytest.param(
            'feat: ' + 'a' * 39 + ' (#22) b',
            ['subject: 53 chars exceeds hard max 50; cut at least 3'],
            id='suffix not at the end',
        ),
        pytest.param(
            'feat: ' + 'a' * 45,
            ['subject: 51 chars exceeds hard max 50; cut at least 1'],
            id='51, no suffix',
        ),
    ),
)
def test_a_squash_suffix_can_go_uncounted(subject: str, errors: list[str]) -> None:
    """With `allow_squash_suffix`, a trailing ` (#N)` does not count.

    A pull request merged into another pull request's branch leaves GitHub's squash
    commit, suffix included, among the commits a later check reads.
    """
    assert check_subject(subject, allow_squash_suffix=True).errors == errors


def test_a_typed_suffix_counts_by_default() -> None:
    """A title is measured as typed; GitHub appends its suffix only when squashing."""
    found = check_subject('feat: ' + 'a' * 44 + ' (#22)', label='title')
    assert found.errors == ['title: 56 chars exceeds hard max 50; cut at least 6']


@pytest.mark.parametrize('setting', ('off', 'OFF', ' Off ', 'none', 'false'))
def test_off_leaves_the_length_unchecked(setting: str) -> None:
    """`off`, `none` or `false`, in any case, means no maximum."""
    assert parse_max_length(setting) is None


@pytest.mark.parametrize(('setting', 'maximum'), (('72', 72), (' 50 ', 50), (60, 60)))
def test_a_positive_whole_number_is_the_maximum(
    setting: int | str, maximum: int
) -> None:
    """A positive whole number, as text or an integer, is the maximum."""
    assert parse_max_length(setting) == maximum


@pytest.mark.parametrize('setting', ('', 'sixty', '0', '-3', '3.5'))
def test_an_unusable_maximum_is_an_error(setting: str) -> None:
    """A setting that is neither a positive whole number nor `off` raises."""
    with pytest.raises(ValueError, match='positive whole number or off'):
        parse_max_length(setting)


def test_the_argparse_type_returns_the_parsed_maximum() -> None:
    """The `--max-length` type hands the check a number, or None for `off`."""
    assert max_length_argument('72') == 72
    assert max_length_argument('off') is None


def test_a_skipped_length_is_an_unchecked_one() -> None:
    """Skipping the length rule passes a long line, as no maximum does."""
    assert check_subject('feat: ' + 'a' * 194, skip={Rule.LENGTH}).ok  # 200 chars


# -- Skipping rules --

# Breaks every rule: no type prefix, 60 characters, a final period, and a first word
# that is capitalized and in the past tense.
_BREAKS_EVERY_RULE = 'Added retries to the uploader and to the downloader as well.'

_FINDING_OF = {
    Rule.CONVENTIONAL: 'not Conventional Commit form',
    Rule.LENGTH: 'exceeds hard max',
    Rule.PERIOD: 'must not end with a period',
    Rule.LOWERCASE: 'must start lowercase',
    Rule.IMPERATIVE: 'may not be imperative',
}


def _rules_reported(found: Findings) -> set[Rule]:
    """Return the rules `found` holds a finding of."""
    messages = *found.errors, *found.warnings
    return {
        rule
        for rule, marker in _FINDING_OF.items()
        if any(marker in message for message in messages)
    }


def test_the_sample_breaks_every_rule() -> None:
    """With nothing skipped, the sample line draws a finding from every rule."""
    assert set(_FINDING_OF) == set(Rule)
    assert _rules_reported(check_subject(_BREAKS_EVERY_RULE)) == set(Rule)


@pytest.mark.parametrize('rule', list(Rule), ids=str)
def test_a_skipped_rule_is_the_only_one_not_reported(rule: Rule) -> None:
    """Skipping one rule removes its finding and no other."""
    found = check_subject(_BREAKS_EVERY_RULE, skip={rule})
    assert _rules_reported(found) == set(Rule) - {rule}


def test_skipping_every_rule_reports_nothing() -> None:
    """With every rule skipped, even the worst line is clean."""
    assert check_subject(_BREAKS_EVERY_RULE, skip=set(Rule)) == Findings()


@pytest.mark.parametrize(
    ('subject', 'first_word'),
    (
        pytest.param('Guard the empty body', 'Guard', id='no prefix'),
        pytest.param('deps: Bump the lock', 'Bump', id='unknown type'),
        pytest.param('api(v2)!: Drop a field', 'Drop', id='scope and marker'),
        pytest.param('[PLT-12] Add a rule', 'Add', id='ticket key'),
    ),
)
def test_without_the_form_rule_the_first_word_follows_any_prefix(
    subject: str, first_word: str
) -> None:
    """The first word is the description's: past a `word(scope)!: ` prefix of any word.

    Without a prefix, the description is the whole line.
    """
    found = check_subject(subject, skip={Rule.CONVENTIONAL})
    assert found.errors == [
        (
            f"subject: subject must start lowercase ('{first_word}'); if that word is "
            'a name or an acronym, open on another word'
        )
    ]


@pytest.mark.parametrize(
    ('setting', 'rules'),
    (
        pytest.param('', set(), id='empty'),
        pytest.param('conventional', {Rule.CONVENTIONAL}, id='one'),
        pytest.param(
            'Conventional, LOWERCASE',
            {Rule.CONVENTIONAL, Rule.LOWERCASE},
            id='commas, any case',
        ),
        pytest.param(
            '\n  conventional\n  lowercase\n',
            {Rule.CONVENTIONAL, Rule.LOWERCASE},
            id='YAML block',
        ),
        pytest.param('period,,period', {Rule.PERIOD}, id='repeated'),
    ),
)
def test_rule_names_parse_from_any_separator(
    setting: str, rules: AbstractSet[Rule]
) -> None:
    """Names are separated by spaces, commas or newlines, and read in any case."""
    assert parse_rules(setting) == rules


@pytest.mark.parametrize(
    ('setting', 'unknown'),
    (
        ('conventional case', "unknown rule 'case'"),
        ('case, mood', "unknown rules 'case', 'mood'"),
    ),
)
def test_an_unknown_rule_name_is_an_error(setting: str, unknown: str) -> None:
    """The error names each unknown name, then every rule there is."""
    message = f'{unknown}; the rules are conventional, length, period, lowercase, '
    with pytest.raises(ValueError, match=re.escape(message + 'imperative')):
        parse_rules(setting)


def test_the_argparse_type_returns_the_parsed_rules() -> None:
    """The `--skip-rules` type hands the check rules, and refuses an unknown name."""
    assert rules_argument('period') == {Rule.PERIOD}
    with pytest.raises(argparse.ArgumentTypeError, match="unknown rule 'nope'"):
        rules_argument('nope')


@pytest.mark.parametrize(
    ('skip', 'max_length', 'note'),
    (
        pytest.param(set(), 50, '', id='every rule ran'),
        pytest.param(set(), None, ', length not checked', id='no maximum'),
        pytest.param({Rule.LENGTH}, 50, ', length not checked', id='length skipped'),
        pytest.param(
            {Rule.LOWERCASE, Rule.CONVENTIONAL},
            50,
            ', conventional and lowercase not checked',
            id='two, in rule order',
        ),
        pytest.param(
            {Rule.IMPERATIVE, Rule.CONVENTIONAL},
            None,
            ', conventional, length and imperative not checked',
            id='three',
        ),
    ),
)
def test_the_note_names_each_rule_that_did_not_run(
    skip: Collection[Rule], max_length: int | None, note: str
) -> None:
    """The verdict's note lists the unchecked rules in the order they run."""
    assert unchecked_note(skip, max_length) == note


# -- Warnings: judgments advise and never block --


def test_a_past_tense_first_word_warns_only() -> None:
    """A past-tense subject advises but does not block."""
    found = check_subject('feat: added a rule')
    assert found.ok
    assert found.warnings == ["subject: subject may not be imperative ('added')"]


@pytest.mark.parametrize(
    'subject',
    ('feat: adding a rule', 'feat: bringing in a rule', 'fix: trying the fallback'),
)
def test_a_gerund_first_word_warns_only(subject: str) -> None:
    """A gerund subject advises but does not block, a y before the -ing included."""
    found = check_subject(subject)
    assert found.ok
    assert any('imperative' in w for w in found.warnings)


@pytest.mark.parametrize(
    'subject',
    (
        'docs: bring the guide up to date',
        'feat: string the steps together',
        'fix: ping the host before the call',
    ),
)
def test_a_verb_ending_in_ing_is_not_a_gerund(subject: str) -> None:
    """A verb whose own ending is -ing, such as bring, raises no mood warning."""
    assert check_subject(subject).warnings == []


@pytest.mark.parametrize('plan_id', ('F5', 'S3', 'Phase 2', 'Slice 1a'))
def test_a_plan_identifier_is_not_reported_by_default(plan_id: str) -> None:
    """The plan identifier warning is off unless the caller asks for it."""
    assert not check_subject(f'feat: add {plan_id} probe').warnings


@pytest.mark.parametrize('plan_id', ('F5', 'S3', 'Phase 2', 'Slice 1a'))
def test_a_plan_identifier_warns_only_when_asked(plan_id: str) -> None:
    """With `warn_plan_ids`, a plan identifier advises but does not block."""
    found = check_subject(f'feat: add {plan_id} probe', warn_plan_ids=True)
    assert found.ok
    assert found.warnings == [
        'subject: contains a plan identifier; keep it out of the subject'
    ]


@pytest.mark.parametrize('plan_id', ('Slice1', 'Slice 1', 'Slice A', 'Slice two'))
def test_a_slice_is_a_plan_identifier(plan_id: str) -> None:
    """A slice is named by a number, a letter or a word."""
    assert check_subject(f'feat: add {plan_id}', warn_plan_ids=True).warnings


@pytest.mark.parametrize('word', ('Sliced', 'Slices', 'SliceHeader', 'Phases', 'S3x'))
def test_a_longer_word_is_not_a_plan_identifier(word: str) -> None:
    """A word that only begins as a plan identifier does is not one."""
    assert not check_subject(f'feat: add {word} data', warn_plan_ids=True).warnings
