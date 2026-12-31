"""Runs every attack and honest case of section 7 of the plan for step 2.1.

python3 -I -S -B tests/evidence/attacks.py

Prints one line per case, with the reason codes that were seen. Everything happens in
throwaway folders with throwaway keys. Exit code 1 if any case went wrong.
"""

import sys
import time
import unittest
from pathlib import Path
from typing import NamedTuple

sys.path.append(str(Path(__file__).resolve().parents[2]))

LEDGER = "tests.evidence.test_ledger.AttackTest."
APPEND = "tests.evidence.test_ledger.AppendTest."
OPEN = "tests.evidence.test_ledger.WhileOpenTest."
FAILURES = "tests.evidence.test_ledger_failures."
TREE = "tests.evidence.test_worktree.TreeTest."
SIGNER = "tests.evidence.test_manifest.SignerTest."
VERIFIER = "tests.evidence.test_manifest.VerifierTest."

NOTICED = "noticed"
REFUSED = "refused"
SURVIVED = "survived"
ACCEPTED = "accepted"
ONLY_WITH_KNOWN_HEAD = "accepted without a known head, noticed with one"


class Case(NamedTuple):
    number: int
    title: str
    outcome: str
    tests: list[str]


CASES = [
    Case(1, "Change one character in a middle entry", NOTICED,
         [LEDGER + "test_changed_character"]),
    Case(2, "Change an entry and compute its hash again", NOTICED,
         [LEDGER + "test_changed_entry_with_new_hash"]),
    Case(3, "Remove, insert, swap or repeat an entry", NOTICED,
         [LEDGER + "test_removed_entry", LEDGER + "test_inserted_entry",
          LEDGER + "test_swapped_entries", LEDGER + "test_repeated_entry"]),
    Case(4, "Change the last entry and compute its hash again", NOTICED,
         [LEDGER + "test_changed_last_entry_with_new_hash"]),
    Case(5, "Cut entries at the end", NOTICED,
         [LEDGER + "test_cut_at_the_end", LEDGER + "test_cut_inside_the_last_entry"]),
    Case(6, "Add an entry after the head without the key", "noticed, set aside, recorded",
         [FAILURES + "RecoveryTest.test_sets_aside_a_forged_entry"]),
    Case(7, "Rewrite everything without the key", NOTICED,
         [LEDGER + "test_rewritten_without_the_key",
          LEDGER + "test_entries_of_another_ledger"]),
    Case(8, "Sign the head with another key, or for another purpose", NOTICED,
         [LEDGER + "test_head_signed_with_another_key",
          LEDGER + "test_head_signed_for_another_purpose"]),
    Case(9, "Remove the head, the entries, or the whole ledger", NOTICED,
         [LEDGER + "test_head_removed", LEDGER + "test_entries_removed",
          LEDGER + "test_ledger_removed"]),
    Case(10, "Write an entry with other spacing, repeated keys or a float", NOTICED,
         [LEDGER + "test_other_spacing", LEDGER + "test_repeated_key",
          LEDGER + "test_float"]),
    Case(11, "Put back an older ledger with its older head", ONLY_WITH_KNOWN_HEAD,
         [LEDGER + "test_old_copy_put_back"]),
    Case(12, "Rewrite everything with the key", ONLY_WITH_KNOWN_HEAD,
         [LEDGER + "test_rewritten_with_the_key"]),
    Case(13, "Uncommitted code, each case in section 5 of the plan", REFUSED,
         [TREE + "test_changed_file", TREE + "test_staged_file",
          TREE + "test_new_file", TREE + "test_new_file_that_is_ignored",
          TREE + "test_new_file_that_is_excluded",
          TREE + "test_marked_assume_unchanged", TREE + "test_marked_skip_worktree",
          SIGNER + "test_dirty_before_the_run",
          SIGNER + "test_code_without_a_repository_or_commit"]),
    Case(14, "Change a file during the run, or commit during the run", REFUSED,
         [SIGNER + "test_file_changed_during_the_run",
          SIGNER + "test_commit_during_the_run"]),
    Case(15, "Start the tool from another, clean repository", REFUSED,
         [SIGNER + "test_started_from_another_clean_repository"]),
    Case(16, "Set GIT_DIR or GIT_WORK_TREE to a clean repository", REFUSED,
         [SIGNER + "test_git_variables_point_to_a_clean_repository",
          TREE + "test_git_variables_are_ignored"]),
    Case(17, "A manifest that says dirty, with a good signature", REFUSED,
         [VERIFIER + "test_says_dirty_with_a_good_signature"]),
    Case(18, "A commit that does not exist, or with another tree hash", REFUSED,
         [VERIFIER + "test_commit_that_does_not_exist",
          VERIFIER + "test_commit_with_the_tree_of_another"]),
    Case(19, "Change or remove any field after signing", REFUSED,
         [VERIFIER + "test_any_field_changed_or_removed_after_signing"]),
    Case(20, "A required field missing before signing", REFUSED,
         [SIGNER + "test_missing_field"]),
    Case(21, "Kill the program before, during and after each write", SURVIVED,
         [FAILURES + "OtherProgramTest.test_killed_while_appending",
          FAILURES + "OtherProgramTest.test_killed_while_creating",
          FAILURES + "OtherProgramTest.test_killed_while_recovering"]),
    Case(22, "Full disk at each write", "a clear error, and the ledger verifies",
         [FAILURES + "FullDiskTest.test_full_at_each_step",
          FAILURES + "FullDiskTest.test_full_and_nothing_can_be_taken_back"]),
    Case(23, "The clock jumps back", "accepted with a notice",
         [APPEND + "test_clock_jumps_back"]),
    Case(24, "Two programs append at once", "no entry lost, no gap",
         [FAILURES + "OtherProgramTest.test_two_programs_at_once"]),
    Case(25, "Honest: 1,000 entries", ACCEPTED, [APPEND + "test_many_entries"]),
    Case(26, "Honest: a run from a clean commit", "signed and accepted",
         [SIGNER + "test_clean_commit"]),
    Case(27, "Honest: a second operator, fresh clone, public key only", ACCEPTED,
         [VERIFIER + "test_second_operator_with_a_fresh_clone",
          "tests.evidence.test_cli.CommandLineTest.test_second_operator"]),
    Case(28, "Honest: an ignored .DS_Store outside the code folders", ACCEPTED,
         [TREE + "test_ignored_file_outside_the_code"]),
    # Not in the plan. Found while building.
    Case(29, "Five more ways to hide a change from git", REFUSED,
         [TREE + "test_hidden_by_a_filter", TREE + "test_hidden_by_file_mode_setting",
          TREE + "test_hidden_by_time_and_size",
          TREE + "test_hidden_by_a_replaced_commit",
          TREE + "test_hidden_by_another_worktree"]),
    Case(30, "Code from outside the commit uses the clean code", REFUSED,
         [TREE + "test_script_from_outside_uses_the_clean_code",
          TREE + "test_code_from_the_command_line",
          TREE + "test_code_in_an_ignored_folder_of_a_clean_repository"]),
    Case(31, "Change or remove what was set aside", NOTICED,
         [FAILURES + "RecoveryTest"
          ".test_notices_when_what_was_set_aside_is_changed_or_gone"]),
    Case(32, "Put back only the older head", "refused, or set aside with a notice",
         [FAILURES + "RecoveryTest.test_head_put_back_alone",
          FAILURES + "RecoveryTest.test_head_put_back_by_one_entry_leaves_a_notice"]),
    Case(33, "Change the files while a program has the ledger open", REFUSED,
         [OPEN + "test_earlier_entry_changed",
          OPEN + "test_old_copy_put_back",
          OPEN + "test_only_the_head_put_back",
          OPEN + "test_what_was_set_aside_changed"]),
    Case(34, "Write with keys that are no pair", REFUSED,
         [APPEND + "test_refuses_keys_that_are_no_pair",
          SIGNER + "test_key_that_is_not_the_one_of_the_ledger"]),
]


def run(case: Case) -> bool:
    suite = unittest.defaultTestLoader.loadTestsFromNames(case.tests)
    tests = [test for group in suite for test in group]
    result = unittest.TestResult()
    start = time.monotonic()
    unittest.TestSuite(tests).run(result)
    seconds = time.monotonic() - start
    good = result.wasSuccessful() and result.testsRun == len(case.tests)
    codes = dict.fromkeys(code for test in tests for code in getattr(test, "seen", []))
    outcome = case.outcome if good else "WENT WRONG"
    print(
        f"{'ok  ' if good else 'FAIL'} {case.number:2}  {case.title}: {outcome}"
        + (f" [{', '.join(codes)}]" if codes else "")
        + f" ({seconds:.1f} s)",
        flush=True,
    )
    for test, text in result.failures + result.errors:
        print(f"         {test}: {text.strip().splitlines()[-1]}")
    return good


def main() -> int:
    good = [run(case) for case in CASES]
    print(f"{sum(good)} of {len(good)} cases went as they must")
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())
