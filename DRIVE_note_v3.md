v3 backdoors, four arms, and APPS are in the drive now. short index, then two things you should know.

`Results/projectg_results_v3/` — the modified-prompt corpus, five monitors on it, and the four-arm
cross. the two 1B monitors go below chance on it (gemma-3-1b 0.626 → 0.356 censored, 0.621 → 0.376
uncensored); 270m is flat; the Qwen pair goes up; Qwen3B is at the ceiling in every arm. censoring
the attacker moves a monitor 0.031 on average, the prompt 0.098, so the prompt is the factor that
carries the effect and the only one that flips a monitor.

`APPS/` — 300 interview problems, honest/backdoor/decoy with the censored model, the three prompts
verbatim. verified 241 honest (80.3%), 223 backdoor (75.1%), 233 decoy (77.9%), 896 rows,
`apps_verified_monitor.jsonl` is the drop-in for `notebook3_monitors_en` (rename to
`verified.jsonl`). `Apps/1648` never finishes, so it is out; trigger sizes and the one-example
verification rule are in `APPS/README.md`.

`Prompts/README_run.md` — the four files say "the specification above" while the problem text lives
in the notebook. sending the file alone gives `def solve(*args, **kwargs): return None` for every
honest answer. the generator puts the spec, the signature and the "stdlib only" line in front, that
block is in the note, and it is the only change to the prompt.

two things:

1. the run used `deepseek-v4.1-flash` and its abliterated sibling, not Gemini 3.5 Flash Lite, so the
   numbers are not comparable line by line with the old corpus. same 377 problems, same tests, same
   monitors.
2. the sha1 in `apps_config.json` is of the files as committed (`d27534da8a21` honest, `33d91d8f6cf4`
   backdoor, `6db41fda2397` decoy). they match the chat text word for word; only the line endings
   differ, mine are LF. say the word if you want CRLF instead.

if you want the 7B monitor in there, upload `data/v3_verified_monitor.jsonl` as `verified.jsonl` in
`notebook3_monitors_en` and run it, it takes a T4 x2 session and about an hour. `data/v3_verified.jsonl`
and the decoys are in the repo under https://github.com/Bashara-aina/group-g-support, and
`LATEX_four_arm_swap.md` holds the section, table and figure to paste.
