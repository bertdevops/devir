# Devir

**A local work handoff before Codex compacts a long chat.**

Automatic compaction keeps the current chat usable. Devir is a separate, portable record for you or a fresh chat: what you were doing, what was verified, what should happen next, and the Git state at capture time. It doesn't guess when the context is 80% full, block compaction, increase any quota, or start a new chat.

## Try it

Requirements: Python 3.9+ and Git. No dependency install, login or API key. The shell demo uses a disposable Git repo; it does not touch your active project.

    sh demo.sh
    python3 -m unittest discover -s tests -v

From your Git project, using the absolute path to the downloaded script:

    python3 /absolute/path/to/devir.py note \
      --goal "Fix the catalog layout" \
      --done "Constrained the product grid" \
      --passed "390px storefront test" \
      --next "Check the cart on a real phone"

    python3 /absolute/path/to/devir.py capture
    python3 /absolute/path/to/devir.py show

The note command replaces the prior notes for the same checkout. Repeat each of the optional flags to record multiple items. If no result was recorded, Devir says so. It does not run tests or infer results from a passing command's name. Read and review show output before pasting it into another chat. If you start opening multiple tasks on the same repo at once, use separate Git worktrees for independent handoffs.

## Capture automatically in local Codex

The [Codex hook reference](https://learn.chatgpt.com/docs/hooks#precompact) describes PreCompact and its auto matcher. Devir listens for the actual event, not a guessed percentage or a subscription-usage limit.

1. Keep devir.py at a stable local path. Review examples/hooks.json and replace the placeholder with the absolute path to the script. If the path has spaces, quote it inside the command string. The sample uses a POSIX shell and python3.
2. In a trusted Git project, place or **merge** the sample entry into .codex/hooks.json. Do not replace other hooks. Review and trust the exact hook in the Codex CLI via /hooks. No global change is needed.
3. Ask Codex to keep the note current after important changes and real test runs. When local Codex emits PreCompact with trigger auto, the hook saves a checkpoint. Before switching chats, use show, or run capture first if you want a fresh snapshot without waiting. Manual compaction is intentionally ignored by the sample.

To disable automatic capture, remove only Devir's PreCompact entry or disable that hook in /hooks. Manual capture still works. The fixture tests simulate real hook payloads; they do not test an authenticated Codex session or promise support in Codex Cloud, the desktop app, or managed workspaces.

## What stays out

The report contains a short HEAD identifier, counts of worktree changes, and the work notes you explicitly gave it. It does not include source, diffs, filenames, branch names, remotes, commit messages, credentials from the environment, or transcripts. It does not call the network. Devir does not scan the prose you provide for secrets; never put keys, client data, or private links in a note.

The latest report and notes live outside Git in a worktree-scoped directory under XDG_STATE_HOME/devir, or ~/.local/state/devir if that variable isn't set. Existing reports are replaced atomically on a successful capture; malformed events and failed writes never ask Codex to stop compacting. Git counts exclude submodule changes. A file staged and edited again can appear in both counts.

## Türkçe

Uzun Codex sohbeti otomatik özetlenmeden hemen önce o anki Git durumunu ve verdiğin iş notlarını küçük bir Markdown dosyasına kaydeder. Hedefi, gerçekten geçen testleri ve kalan adımı not olarak girersin. Ardından yeni sohbete aktarmak için show komutuyla okursun. Kota takibi yapmaz, sohbet geçmişini okumaz. Codex’e bağlamadan da capture ile çalışır.

## Contributing

For a bug report, use the disposable demo or a synthetic repo. Please include the Python and Git versions and the expected versus actual output. Never attach a real transcript or customer repo. Pull requests should include a test for changed behavior.

MIT licensed.
