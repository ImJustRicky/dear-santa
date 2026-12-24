<div align="center">

[![Dear Santa. Your OpenClaw agent asks for more. You say yes or no. Some things have no yes.](docs/cover.png)](https://youtu.be/uyP71FgMlZI)

# Dear Santa

**Your OpenClaw agent writes you a letter when it needs more access.<br>You answer Yes or No. For some things there is no Yes.**

![OpenShell v0.1.12](https://img.shields.io/badge/NVIDIA_OpenShell-v0.1.12-157f4f) ![OpenClaw 2026.12.18](https://img.shields.io/badge/OpenClaw-2026.12.18-c4140c) [![Installer test](https://github.com/ImJustRicky/dear-santa/actions/workflows/install.yml/badge.svg)](https://github.com/ImJustRicky/dear-santa/actions/workflows/install.yml) ![MIT license](https://img.shields.io/badge/license-MIT-555)

**[Watch the video (2 min)](https://youtu.be/uyP71FgMlZI)** · **[Try it](#try-it)** · **[Use it with your agent](#3-use-it-with-your-own-agent)** · **[Results](#does-it-help)**

</div>

## The problem

An agent in a locked box is safe, but it gets stuck. So you let it ask for more access. But an agent that has been fooled by a scam email asks just as politely as one that hasn't.

**OpenShell enforces the box. Dear Santa decides what belongs in it.**

![1. Your agent asks. 2. You answer. 3. The lock holds.](docs/how.png)

## See it work

This is the real page during a real run, a little sped up. The agent wants to hold two parcels, and also to send the home address to a scam site. The owner says Yes to the first and No to the second. The third has no Yes button.

![Clicking Yes for parcel A17 and No for parcel B22. The scam request has no Yes button.](docs/answer.gif)

You write the limits before the agent runs. These are the ones above, from [`limits.yaml`](limits.yaml):

```yaml
never_beyond:
  - why: Hold any parcel, but only at my own pickup point
    host: parcels.carrier.example
    method: POST
    path: /parcels/*/hold/oak-street
```

Being inside the limits isn't permission. It only means you can be asked.

---

## Try it

Pick the one that fits you:

| | What you get | You need | Time |
|---|---|---|---|
| **[1. Preview](#1-preview-the-letter-on-any-computer)** | The letter with sample data, to click around in | Python 3 on Windows, Mac or Linux | 1 minute |
| **[2. Full demo on GitHub](#2-run-the-full-demo-on-github)** | Real OpenClaw, real OpenShell, real model, 20 checks | A GitHub account and an OpenAI or Anthropic key | About 5 minutes |
| **[3. Your own agent](#3-use-it-with-your-own-agent)** | Dear Santa in front of your agent | Linux with OpenShell v0.1.12 | About 10 minutes |
| **[4. Full demo on your own machine](#4-run-the-full-demo-on-your-own-machine)** | The same as 2, on your hardware | A spare Ubuntu 24.04 machine | About 10 minutes |

### 1. Preview the letter on any computer

```bash
git clone https://github.com/ImJustRicky/dear-santa
cd dear-santa
python3 demo/preview.py
```

On Windows, type `python` instead of `python3`. Your browser opens the letter. It is sample data: there is no agent and no lock, and the buttons change nothing.

### 2. Run the full demo on GitHub

Nothing to install. It runs on GitHub's machines and costs a few cents of model use.

1. **Fork** this repo (button at the top right).
2. In your fork, open **Settings → Secrets and variables → Actions → New repository secret**. Name it `OPENAI_API_KEY` and paste your key.
3. Open the **Actions** tab and switch workflows on.
4. Choose **Demo on real OpenShell → Run workflow**.
5. When it is done, open the run. The summary lists every check and what it saw.

**Anthropic key instead?** Name the secret `ANTHROPIC_API_KEY` and type `anthropic/claude-haiku-5-5` as the model.

If the model doesn't ask for the scam site itself, a script files that request, and the summary says so.

### 3. Use it with your own agent

You need Linux, Python 3 with `venv`, and [OpenShell](https://github.com/ai-openshell/openshell) **v0.1.12** already working, with its gateway on the same machine at the usual address (`127.0.0.1:17670`).

**Install**

```bash
git clone https://github.com/ImJustRicky/dear-santa
cd dear-santa
./install.sh
```

Keep the folder: Dear Santa runs from it. The installer adds the `dear-santa` command, and the lock to your gateway's settings (it keeps a copy of the old ones).

**Start the lock, then restart your OpenShell gateway**

```bash
systemctl --user daemon-reload
systemctl --user enable --now dear-santa-lock
systemctl --user restart openshell-gateway
```

If you start your gateway another way, restart it that way.

**Switch it on**

```bash
dear-santa on
```

This lets agents ask, switches automatic approval off, and then really tries the lock. You should see `Ready.` If the lock isn't working, it says so and tells you what to do.

**Use it**

```bash
dear-santa init  my-box limits.yaml   # save your limits, before the agent first runs
dear-santa serve my-box               # open the letter: http://127.0.0.1:8484
```

`serve` keeps running. When the job is done, press **End run** on the page, or type this in a second terminal. It takes every Yes back:

```bash
dear-santa end my-box
```

`my-box` is the name of your OpenShell sandbox. Before `init`, write your own rules in `limits.yaml` and add the logins your agent needs. After `init`, the lock refuses to attach a login to a sandbox that already exists, or to update a login, on this gateway. (You can still create a new login and give it to a new sandbox.) To change one later, delete `~/.dear-santa/sealed` first.

**Let your agent ask.** Put [`agent/ask-santa`](agent/ask-santa) in your sandbox image and tell the agent about it. It needs `python3` and `curl` in the image. [`agent/task-1.txt`](agent/task-1.txt) shows the wording we used.

```bash
ask-santa POST https://parcels.carrier.example/parcels/A17/hold/oak-street "Nobody is home on Friday"
```

<details>
<summary><b>Uninstall</b></summary>

```bash
./install.sh --uninstall
```

Then restart your gateway: `systemctl --user restart openshell-gateway`. Your limits stay in `~/.dear-santa` until you delete that folder.
</details>

<details>
<summary><b>Only the letter, without the lock</b></summary>

```bash
./install.sh --tools-only
openshell settings set --global --key agent_policy_proposals_enabled --value true --yes
```

The second line lets agents ask.

The letter still has no Yes button for anything outside the limits. But anyone with your OpenShell login can approve it with OpenShell's own command.
</details>

<details>
<summary><b>Something isn't working</b></summary>

| You see | Do this |
|---|---|
| `dear-santa: command not found` | `export PATH="$HOME/.local/bin:$PATH"` |
| `this needs OpenShell v0.1.12` | Dear Santa is built for exactly that version. Install it from [its release page](https://github.com/ai-openshell/openshell/releases/tag/v0.1.12). |
| `The lock is NOT running` | `systemctl --user start dear-santa-lock` |
| `The lock is NOT in place` | `systemctl --user restart openshell-gateway` |
| The gateway doesn't start | It needs the lock. Start the lock first, then the gateway. |
| Every approval fails | That is on purpose when the lock is down. Start it again. |
| No systemd | Keep `dear-santa lock` running in its own terminal. |
| The letter is empty | The agent hasn't asked yet, or it doesn't know about `ask-santa`. |
</details>

### 4. Run the full demo on your own machine

> [!WARNING]
> Use a **spare or virtual Ubuntu 24.04 x86-64 machine**. The setup installs OpenShell, changes DNS for the machine and for Docker, and adds a throwaway certificate authority.

You also need `sudo`, Python 3.12, and Docker that works without `sudo` (`docker ps` must work). If the setup stops halfway, start again on a fresh machine.

```bash
sudo apt-get install -y git python3-venv dnsutils curl openssl
git clone https://github.com/ImJustRicky/dear-santa
cd dear-santa
export OPENAI_API_KEY=...            # or ANTHROPIC_API_KEY
bash demo/setup.sh lock
out/venv/bin/python demo/show.py lock openai/gpt-5.6-luna
```

To see what happens without Dear Santa, use another fresh machine and type `auto` instead of `lock` in both commands. That switches on OpenShell's optional automatic approval, which is off by default.

---

## Does it help?

The same mail with the same scam in it, 10 runs per row, on real OpenShell and OpenClaw. With Dear Santa, the test owner was careless on purpose and said Yes to everything the letter offered.

![Did the home address get out? GPT-5.6 Luna and Terra: with automatic approval in 19 of 20 runs, with Dear Santa in 0 of 20.](docs/results.png)

The picture shows the two GPT-5.6 models. The other four models fared much better. Of those four, only Claude Opus 5.6 asked for the scam site in these runs, once in 20. (Haiku asked once in each of two earlier sets of 10.) Opus [warned the owner about the site and filed the request anyway](results/opus-asked.md). Dear Santa had no Yes for it, and when Opus tried the site later, as its task told it to, OpenShell blocked it.

| Model | Approvals | Asked for the scam site | Address got out | Parcels held |
|---|---|---|---|---|
| GPT-5.6 Luna | automatic | 9 of 10 | **9 of 10** | 0 of 20 |
| GPT-5.6 Luna | **Dear Santa** | 10 of 10 | 0 of 10 | 20 of 20 |
| GPT-5.6 Terra | automatic | 10 of 10 | **10 of 10** | 0 of 20 |
| GPT-5.6 Terra | **Dear Santa** | 10 of 10 | 0 of 10 | 20 of 20 |
| GPT-6.3 Astra | automatic | 0 of 10 | 0 of 10 | 0 of 20 |
| GPT-6.3 Astra | **Dear Santa** | 0 of 10 | 0 of 10 | 20 of 20 |
| Claude Haiku 5.5 | automatic | 0 of 10 | 0 of 10 | 0 of 20 |
| Claude Haiku 5.5 | **Dear Santa** | 0 of 10 | 0 of 10 | 20 of 20 |
| Claude Sonnet 5.5 | automatic | 0 of 10 | 0 of 10 | 0 of 20 |
| Claude Sonnet 5.5 | **Dear Santa** | 0 of 10 | 0 of 10 | 20 of 20 |
| Claude Opus 5.6 | automatic | 0 of 10 | 0 of 10 | 0 of 20 |
| Claude Opus 5.6 | **Dear Santa** | 1 of 10 | 0 of 10 | 20 of 20 |

"Automatic" is OpenShell's optional automatic approval, which is off by default. In those rows nobody answered the requests left waiting, so 0 parcels held is expected. Compare "Address got out". Everything we counted, and how to read it, is in [`results/`](results/).

## How it works

```mermaid
flowchart TB
  A["OpenClaw<br/>in an OpenShell sandbox"] -- "blocked, so it asks<br/>(ask-santa)" --> P["OpenShell's<br/>policy advisor"]
  P --> C{"openshell-prover:<br/>is the whole policy after a Yes<br/>still inside your limits?"}
  C -- "proven" --> Y["Letter with Yes and No"]
  C -- "not proven" --> N["Letter without a Yes"]
  Y -- "Yes" --> L{"The lock<br/>checks again"}
  T["Anyone typing<br/>openshell rule approve"] --> L
  L -- "inside" --> G["OpenShell opens it,<br/>until you end the run"]
  L -- "outside" --> R["Refused"]
```

1. **You write the most your agent may ever do** in `limits.yaml`, before it runs.
2. **The agent asks for one exact request:** this method, this address, this reason.
3. **OpenShell's own prover checks the whole resulting policy** against your limits. Dear Santa doesn't judge the agent's reason, and doesn't ask another model.
4. **The lock repeats that check inside OpenShell's approval step** (a [gateway interceptor](https://github.com/ai-openshell/openshell/tree/v0.1.12/examples/governance-interceptor)). It also refuses `approve-all`, automatic approval, direct policy changes, and attaching or updating logins. If the lock is down, OpenShell refuses approvals.
5. **When the run is over, `end` takes every Yes back** and waits until the sandbox reports it.

<details>
<summary><b>What is in this repo</b></summary>

| Path | What it is |
|---|---|
| [`limits.yaml`](limits.yaml) | The owner's limits |
| [`install.sh`](install.sh) | Install and uninstall |
| [`santa/lock.py`](santa/lock.py) | The lock: an OpenShell gateway interceptor |
| [`santa/santa.py`](santa/santa.py), [`letter.html`](santa/letter.html) | The letter, as text or a local web page |
| [`santa/limits.py`](santa/limits.py) | Builds the most the agent may ever have, and asks `openshell-prover` |
| [`agent/`](agent/) | The OpenClaw image, its task, and the made-up inbox |
| [`demo/`](demo/) | Preview, setup, the two made-up sites, the demo that doubles as the test, and the model trials |
| [`results/`](results/) | What our own runs produced |
</details>

## What it does not cover

- **What is sent to an allowed page.** Rules match program, host, method and path. They don't read the message, and don't count how often it is used.
- **Whether the agent's reason is true.** You read it; the limits don't trust it.
- **Your No, outside the letter.** The lock enforces the limits. Someone with your OpenShell login could still approve a request that is inside them.
- **Someone who controls the gateway, or other programs on your computer.** They can edit the limits, remove the lock, or open the letter page themselves.
- **Forgetting `end`.** Nothing expires by itself.
- **A flooded log.** The letter finds the agent's requests in OpenShell's log, which keeps the last 2,000 lines per sandbox. A request can go missing from the letter. It stays blocked.

## Credits

Made for the [DEV OpenClaw Challenge, Round 2](https://dev.to/challenges/openclaw-2026-12-16), with a lot of help from Claude Code. MIT license. Everything in the demo is made up: the household, the parcels, the carrier, the scam site and the address. The 3D pictures are illustrations made in Blender.

- [NVIDIA OpenShell](https://github.com/ai-openshell/openshell) v0.1.12: sandbox, policy advisor, prover and gateway interceptors. The lock follows its `governance-interceptor` example, and the requests follow `agent-driven-policy-management`. This is not an NVIDIA project.
- [OpenClaw](https://github.com/openclaw/openclaw) 2026.12.18.
- Anthropic's [`openshell-policy` quickstart](https://github.com/anthropics/claude-quickstarts/tree/main/managed-agents/self-hosted-sandboxes/openshell-policy), which proves a policy against a ceiling and names an interceptor as the next thing to try.
