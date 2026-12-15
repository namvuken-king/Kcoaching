/**
 * Publish local dulwich/.git repo to a NEW public GitHub repository.
 * Requires env GITHUB_TOKEN (classic or fine-grained with repo create + contents).
 *
 * Usage:
 *   set GITHUB_TOKEN=ghp_...
 *   node tools/publish_public.mjs [repo-name]
 */
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import git from "isomorphic-git";
import http from "isomorphic-git/http/node";
import { Octokit } from "@octokit/rest";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const token = process.env.GITHUB_TOKEN || process.env.GH_TOKEN;
const repoName = process.argv[2] || "kcoaching";

if (!token) {
  console.error("Missing GITHUB_TOKEN / GH_TOKEN");
  process.exit(2);
}

const octokit = new Octokit({ auth: token });
const { data: user } = await octokit.users.getAuthenticated();
console.log(`auth as ${user.login}`);

let repo;
try {
  const created = await octokit.repos.createForAuthenticatedUser({
    name: repoName,
    private: false,
    description: "TFT Automation — simulator, replay, read-only live advisor",
    auto_init: false,
  });
  repo = created.data;
  console.log(`created ${repo.html_url}`);
} catch (err) {
  if (err.status === 422) {
    const existing = await octokit.repos.get({ owner: user.login, repo: repoName });
    repo = existing.data;
    console.log(`using existing ${repo.html_url} (visibility=${repo.private ? "private" : "public"})`);
    if (repo.private) {
      await octokit.repos.update({ owner: user.login, repo: repoName, private: false });
      console.log("set visibility to public");
    }
  } else {
    throw err;
  }
}

const url = `https://github.com/${user.login}/${repoName}.git`;
const onAuth = () => ({ username: token, password: "x-oauth-basic" });

await git.push({
  fs,
  http,
  dir: root,
  remote: "origin",
  url,
  ref: "main",
  onAuth,
  force: false,
});

console.log(`pushed main -> ${url}`);
console.log(`actions: ${repo.html_url}/actions`);
