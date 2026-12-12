#!/usr/bin/env python3
"""Local tests for rolling-pr.sh. No network: a bare repository stands in for the
remote and a stub stands in for gh. Run: python3 .github/scripts/test_rolling_pr.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HELPER = os.path.join(HERE, "rolling-pr.sh")

GH_STUB = r"""#!/usr/bin/env python3
import json, os, subprocess, sys
state_path = os.environ["GH_STUB_STATE"]
origin = os.environ["GH_STUB_ORIGIN"]
state = json.load(open(state_path))
args = sys.argv[1:]
def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default
def save():
    json.dump(state, open(state_path, "w"))
def tip(branch):
    out = subprocess.run(["git", "-C", origin, "rev-parse", "-q", "--verify", "refs/heads/" + branch],
                         capture_output=True, text=True).stdout.strip()
    return out
state["calls"].append(args[:3]); save()
if args[:2] == ["pr", "list"]:
    head, want = opt("--head"), opt("--state")
    rows = [p for p in state["prs"] if p["head"] == head and p["state"] == want]
    if "headRefOid" in opt("--json", ""):
        print("\n".join(p["headRefOid"] for p in rows))
    elif rows:
        print(rows[0]["number"])
elif args[:2] == ["pr", "create"]:
    number = len(state["prs"]) + 1
    state["prs"].append({"number": number, "head": opt("--head"), "state": "open",
                         "title": opt("--title"), "body": open(opt("--body-file")).read(),
                         "headRefOid": tip(opt("--head"))})
    save()
    print("https://github.com/o/r/pull/%d" % number)
elif args[:2] == ["pr", "edit"]:
    pr = [p for p in state["prs"] if str(p["number"]) == args[2]][0]
    pr["title"], pr["body"] = opt("--title"), open(opt("--body-file")).read()
    pr["edits"] = pr.get("edits", 0) + 1
    save()
elif args[:2] == ["pr", "view"]:
    print("https://github.com/o/r/pull/" + args[2])
elif args[0] == "api" and "/compare/" in args[1]:
    a, b = args[1].split("/compare/")[1].split("...")
    print(subprocess.run(["git", "-C", origin, "merge-base", a, b], capture_output=True, text=True).stdout.strip())
else:
    sys.exit("gh stub: unsupported " + " ".join(args))
"""


def run(argv, cwd, env=None, check=True):
    result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise AssertionError("%s failed: %s %s" % (argv, result.stdout, result.stderr))
    return result


class Bench:
    def __init__(self, root, shallow):
        self.root, self.shallow, self.count = root, shallow, 0
        self.origin = os.path.join(root, "origin.git")
        self.state = os.path.join(root, "gh-state.json")
        json.dump({"prs": [], "calls": []}, open(self.state, "w"))
        bin_dir = os.path.join(root, "bin")
        os.makedirs(bin_dir)
        stub = os.path.join(bin_dir, "gh")
        open(stub, "w").write(GH_STUB)
        os.chmod(stub, 0o755)
        self.env = dict(os.environ, PATH=bin_dir + os.pathsep + os.environ["PATH"],
                        GH_STUB_STATE=self.state, GH_STUB_ORIGIN=self.origin,
                        GITHUB_REPOSITORY="o/r", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
        self.env.pop("ROLLING_PUSH_TOKEN", None)
        run(["git", "init", "-q", "--bare", "-b", "master", self.origin], root, self.env)
        run(["git", "-C", self.origin, "config", "uploadpack.allowAnySHA1InWant", "true"], root, self.env)
        seed = self.clone(full=True)
        self.write(seed, "data/rows.jsonl", "r1\nr2\n")
        self.write(seed, "data/latest.json", "0\n")
        self.write(seed, "other.txt", "a\n")
        self.commit(seed, "seed")
        run(["git", "push", "-q", "origin", "HEAD:refs/heads/master"], seed, self.env)

    def clone(self, full=False):
        self.count += 1
        target = os.path.join(self.root, "work%d" % self.count)
        argv = ["git", "clone", "-q"]
        if self.shallow and not full:
            argv += ["--depth", "1"]
        run(argv + ["file://" + self.origin, target], self.root, self.env)
        return target

    def write(self, work, path, text, append=False):
        full = os.path.join(work, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "a" if append else "w") as stream:
            stream.write(text)

    def commit(self, work, message):
        run(["git", "add", "-A"], work, self.env)
        run(["git", "commit", "-q", "-m", message], work, self.env)

    def helper(self, work, *args, check=True):
        return run(["bash", HELPER] + list(args), work, self.env, check=check)

    def tip(self, branch):
        return run(["git", "-C", self.origin, "rev-parse", "-q", "--verify", "refs/heads/" + branch],
                   self.root, self.env, check=False).stdout.strip()

    def show(self, ref, path):
        result = run(["git", "-C", self.origin, "show", ref + ":" + path], self.root, self.env, check=False)
        return result.stdout if result.returncode == 0 else None

    def is_ancestor(self, old, new):
        return run(["git", "-C", self.origin, "merge-base", "--is-ancestor", old, new],
                   self.root, self.env, check=False).returncode == 0

    def prs(self):
        return json.load(open(self.state))["prs"]

    def calls(self):
        return json.load(open(self.state))["calls"]

    def master_commit(self, files):
        work = self.clone(full=True)
        for path, text in files.items():
            self.write(work, path, text)
        self.commit(work, "master moves")
        run(["git", "push", "-q", "origin", "HEAD:refs/heads/master"], work, self.env)

    def squash_merge(self, branch):
        """What a squash merge does: master gets the branch's tree; the PR records the head."""
        work = self.clone(full=True)
        run(["git", "fetch", "-q", "origin", branch], work, self.env)
        run(["git", "merge", "-q", "--squash", "-X", "theirs", "FETCH_HEAD"], work, self.env)
        run(["git", "commit", "-q", "-m", "squash " + branch], work, self.env)
        run(["git", "push", "-q", "origin", "HEAD:refs/heads/master"], work, self.env)
        state = json.load(open(self.state))
        for pr in state["prs"]:
            if pr["head"] == branch and pr["state"] == "open":
                pr["state"], pr["headRefOid"] = "merged", self.tip(branch)
        json.dump(state, open(self.state, "w"))

    def round(self, branch, mode, files, title):
        work = self.clone()
        for path, text in files.items():
            self.write(work, path, text)
        self.commit(work, title)
        return self.helper(work, "land", "--branch", branch, "--mode", mode, "--title", title, "--body", "body " + title)


class RollingTest(unittest.TestCase):
    shallow = False

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.b = Bench(self.tmp.name, self.shallow)

    def test_carry_keeps_dated_files_and_newest_pointer_in_one_pull_request(self):
        b = self.b
        out = b.round("series/rolling", "carry", {"data/d1.json": "1\n", "data/latest.json": "1\n"}, "day 1")
        self.assertEqual(out.stdout.strip(), "https://github.com/o/r/pull/1")
        tip1 = b.tip("series/rolling")
        out = b.round("series/rolling", "carry", {"data/d2.json": "2\n", "data/latest.json": "2\n"}, "day 2")
        self.assertEqual(out.stdout.strip(), "https://github.com/o/r/pull/1")
        tip2 = b.tip("series/rolling")
        self.assertTrue(b.is_ancestor(tip1, tip2))            # fast-forward, never forced
        self.assertEqual(b.show(tip2, "data/d1.json"), "1\n")  # earlier day carried
        self.assertEqual(b.show(tip2, "data/d2.json"), "2\n")
        self.assertEqual(b.show(tip2, "data/latest.json"), "2\n")  # newest pointer wins
        self.assertEqual(len(b.prs()), 1)
        self.assertEqual(b.prs()[0]["title"], "day 2")
        self.assertIn("1 carried", b.prs()[0]["body"])
        self.assertFalse(any(c[:2] == ["pr", "close"] or c[:2] == ["pr", "merge"] for c in b.calls()))

    def test_carry_never_reverts_what_master_changed_meanwhile(self):
        b = self.b
        b.round("series/rolling", "carry", {"data/d1.json": "1\n", "data/latest.json": "1\n"}, "day 1")
        b.master_commit({"other.txt": "b\n", "data/latest.json": "master\n"})
        work = b.clone()
        b.write(work, "data/d2.json", "2\n")
        b.commit(work, "day 2")
        b.helper(work, "land", "--branch", "series/rolling", "--mode", "carry", "--title", "day 2", "--body", "x")
        tip = b.tip("series/rolling")
        self.assertEqual(b.show(tip, "other.txt"), "b\n")
        self.assertEqual(b.show(tip, "data/latest.json"), "master\n")  # master touched it since: master wins
        self.assertEqual(b.show(tip, "data/d1.json"), "1\n")
        self.assertEqual(b.show(tip, "data/d2.json"), "2\n")

    def test_latest_keeps_only_this_run_in_the_tree_and_the_rest_in_history(self):
        b = self.b
        b.round("cap/rolling", "latest", {"data/cap.json": "v1\n", "data/extra1.json": "x\n"}, "cap 1")
        tip1 = b.tip("cap/rolling")
        b.round("cap/rolling", "latest", {"data/cap.json": "v2\n"}, "cap 2")
        tip2 = b.tip("cap/rolling")
        self.assertTrue(b.is_ancestor(tip1, tip2))
        self.assertEqual(b.show(tip2, "data/cap.json"), "v2\n")
        self.assertIsNone(b.show(tip2, "data/extra1.json"))
        self.assertEqual(b.show(tip1, "data/extra1.json"), "x\n")  # still reachable
        self.assertEqual(len(b.prs()), 1)
        self.assertIn(tip1, b.prs()[0]["body"])

    def test_merged_branch_is_dropped_and_the_next_round_opens_a_new_pull_request(self):
        b = self.b
        b.round("series/rolling", "carry", {"data/d1.json": "1\n", "data/latest.json": "1\n"}, "day 1")
        b.squash_merge("series/rolling")
        b.round("series/rolling", "carry", {"data/d2.json": "2\n", "data/latest.json": "2\n"}, "day 2")
        tip = b.tip("series/rolling")
        self.assertEqual([p["state"] for p in b.prs()], ["merged", "open"])
        self.assertEqual(b.show(tip, "data/d1.json"), "1\n")   # from master now
        self.assertEqual(b.show("master", "data/d1.json"), "1\n")
        parents = run(["git", "-C", b.origin, "rev-list", "--parents", "-n", "1", tip], b.root, b.env).stdout.split()
        self.assertEqual(len(parents), 2)                       # a plain commit on master, no stale history

    def test_branch_pushed_after_its_merge_is_kept_and_not_duplicated(self):
        b = self.b
        b.round("series/rolling", "carry", {"data/d1.json": "1\n", "data/latest.json": "1\n"}, "day 1")
        b.squash_merge("series/rolling")
        state = json.load(open(b.state))
        state["prs"][0]["headRefOid"] = "0" * 40   # the merged head is NOT the branch tip
        json.dump(state, open(b.state, "w"))
        tip1 = b.tip("series/rolling")
        b.round("series/rolling", "carry", {"data/d2.json": "2\n", "data/latest.json": "2\n"}, "day 2")
        tip2 = b.tip("series/rolling")
        self.assertTrue(b.is_ancestor(tip1, tip2))             # kept, not deleted, not forced
        self.assertEqual(b.show(tip2, "data/latest.json"), "2\n")
        self.assertEqual(b.show(tip2, "data/d1.json"), "1\n")

    def test_carry_lines_appends_each_unmerged_row_exactly_once(self):
        b = self.b
        branch = "rows/rolling"

        def capture(rows):
            work = b.clone()
            b.helper(work, "carry-lines", "--branch", branch, "data/rows.jsonl", "data/absent.jsonl")
            b.write(work, "data/rows.jsonl", rows, append=True)
            b.commit(work, "capture")
            run(["git", "push", "-q", "origin", "HEAD:refs/heads/" + branch], work, b.env)  # plain push
            state = json.load(open(b.state))
            if not [p for p in state["prs"] if p["head"] == branch and p["state"] == "open"]:
                state["prs"].append({"number": len(state["prs"]) + 1, "head": branch, "state": "open",
                                     "headRefOid": b.tip(branch)})
                json.dump(state, open(b.state, "w"))

        capture("a1\na2\n")
        capture("b1\nb2\n")
        self.assertEqual(b.show(branch, "data/rows.jsonl"), "r1\nr2\na1\na2\nb1\nb2\n")
        # master receives the first round by another route while the pull request is open
        b.master_commit({"data/rows.jsonl": "r1\nr2\na1\na2\n"})
        capture("c1\nc1\n")   # two identical rows in one round are both kept
        self.assertEqual(b.show(branch, "data/rows.jsonl"), "r1\nr2\na1\na2\nb1\nb2\nc1\nc1\n")
        b.squash_merge(branch)
        capture("d1\n")
        self.assertEqual(b.show(branch, "data/rows.jsonl"), "r1\nr2\na1\na2\nb1\nb2\nc1\nc1\nd1\n")
        self.assertEqual([p["state"] for p in b.prs()], ["merged", "open"])

    def test_refuses_the_base_branch_and_a_staged_uncommitted_change(self):
        b = self.b
        work = b.clone()
        result = b.helper(work, "land", "--branch", "master", "--mode", "latest", "--title", "t", "--body", "x", check=False)
        self.assertNotEqual(result.returncode, 0)
        b.write(work, "other.txt", "staged\n")
        run(["git", "add", "other.txt"], work, b.env)
        result = b.helper(work, "land", "--branch", "x/rolling", "--mode", "latest", "--title", "t", "--body", "x", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(b.tip("x/rolling"), "")
        self.assertEqual(b.show("master", "other.txt"), "a\n")

    def test_unstaged_leftovers_do_not_block_a_landing_and_are_not_landed(self):
        b = self.b
        b.round("series/rolling", "carry", {"data/d1.json": "1\n"}, "day 1")
        work = b.clone()
        b.write(work, "data/d2.json", "2\n")
        run(["git", "add", "data/d2.json"], work, b.env)
        run(["git", "commit", "-q", "-m", "day 2"], work, b.env)
        b.write(work, "other.txt", "regenerated but not staged\n")
        b.helper(work, "land", "--branch", "series/rolling", "--mode", "carry", "--title", "day 2", "--body", "x")
        tip = b.tip("series/rolling")
        self.assertEqual(b.show(tip, "data/d1.json"), "1\n")   # carried through the merge with a dirty tree
        self.assertEqual(b.show(tip, "data/d2.json"), "2\n")
        self.assertEqual(b.show(tip, "other.txt"), "a\n")

    def test_with_push_token_sets_the_header_for_the_child_only(self):
        b = self.b
        work = b.clone()
        env = dict(b.env, ROLLING_PUSH_TOKEN="synthetic-token")
        result = run(["bash", HELPER, "with-push-token", "git", "config", "--get-all",
                      "http.https://github.com/.extraheader"], work, env)
        self.assertEqual(len([l for l in result.stdout.splitlines() if l.startswith("AUTHORIZATION: basic ")]), 1)
        self.assertNotIn("synthetic-token", result.stdout + result.stderr)
        self.assertNotIn("extraheader", open(os.path.join(work, ".git", "config")).read())


class ShallowRollingTest(RollingTest):
    """The same rounds from a depth-1 checkout, which is what actions/checkout gives."""
    shallow = True


if __name__ == "__main__":
    unittest.main()
