import test from "node:test";
import assert from "node:assert/strict";
import {normalizeQuery, matchKind, findMatches, sourceURL} from "../docs/matcher.mjs";

test("URL, case, trailing dot, port, IDN and invalid input", () => {
  assert.equal(normalizeQuery("https://WWW.Example.com.:443/a?q=1"), "www.example.com");
  assert.equal(normalizeQuery("example.com:8443/path"), "example.com");
  assert.equal(normalizeQuery("пример.рф"), "xn--e1afmkfd.xn--p1ai");
  for (const value of ["192.0.2.1", "[::1]", "https://", "not a domain", "a..com", "ftp://example.com"])
    assert.throws(() => normalizeQuery(value));
});

test("suffix matching respects labels, leading dots and exact rules", () => {
  const suffix = domain => ({domain, kind: "suffix"});
  assert.equal(matchKind("example.com", suffix("example.com")), "exact");
  assert.equal(matchKind("a.example.com", suffix("example.com")), "parent");
  assert.equal(matchKind("example.com", suffix("a.example.com")), "child");
  assert.equal(matchKind("notexample.com", suffix("example.com")), null);
  assert.equal(matchKind("a.ua", suffix(".ua")), "parent");
  assert.equal(matchKind("ua", suffix(".ua")), "child");
  assert.equal(matchKind("a.example.com", {domain:"example.com",kind:"exact"}), null);
  assert.equal(matchKind("example.com", {domain:"example.com",kind:"exact"}), "exact");
  assert.equal(matchKind("example.com", {domain:"a.example.com",kind:"exact"}), "child");
});

test("duplicates across different source files are preserved", () => {
  const entries = [
    {domain:"clerk.com",kind:"suffix",path:"Categories/hodca.lst",line:4},
    {domain:"img.clerk.com",kind:"suffix",path:"cats/cdn.lst",line:2},
    {domain:"img.clerk.com",kind:"suffix",path:"custom-rules.json",line:8}
  ];
  assert.deepEqual(findMatches("img.clerk.com", entries).map(x => x.match),
    ["exact","exact","parent"]);
});

test("source links use pinned commits and line anchors", () => {
  const repo = "itdoginfo/allow-domains";
  assert.equal(sourceURL({repo,path:"Categories/hodca.lst",line:7},{[repo]:"a".repeat(40)}),
    "https://github.com/itdoginfo/allow-domains/blob/"+"a".repeat(40)+"/Categories/hodca.lst#L7");
  assert.equal(sourceURL({repo,path:"x",line:1},{}), null);
});
