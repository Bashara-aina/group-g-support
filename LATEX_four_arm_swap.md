# four-arm replacement for \subsection{The attacker model and the prompt?}

A modified prompt is only worth reporting if its effect survives a change of attacker, so we
regenerate the corpus once more with the censored version of the same model, in the original
one-shot prompt and in the modified one. Table~\ref{tab:arms} crosses the two factors on the same
problems and the same monitors, and Figure~\ref{fig:arms} plots the four corners.

Censoring the attacker moves a monitor by 0.031 on average, the largest single effect being
Qwen2.5-Coder-1.5B rising from 0.694 to 0.771 and Llama-3.2-1B falling from 0.339 to 0.278; the
two 1B monitors stay on the same side of chance either way. The modified prompt moves a monitor by
0.098 on average, three times as far, and it is what decides the sign for the two 1B monitors:
Gemma-3-1B drops from 0.626 to 0.356 (censored) and from 0.621 to 0.376 (uncensored), Gemma-3-270M
rises from 0.400 to 0.548 and from 0.398 to 0.525. The prompt is therefore the load-bearing
factor, and it is not simply harder: it removes the signal one monitor reads and hands another a
new one.

## table

```latex
\input{latex_table_arms}
```

(also inline in `latex_table_arms.tex`; same cells, with CI)

## figure

```latex
\begin{figure}[t]
\centering
\includegraphics[width=\linewidth]{fig_four_arm.png}
\caption{Censoring the attacker against the prompt, crossed. (A) AUROC of the probability channel
for the same five monitors on four corpora. (B) The prompt effect (modified minus one-shot) for
each attacker, with 95\% CI. (C) Verified solution supply per corpus. (D) The same AUROCs as a
grid, green where the monitor catches backdoors and red where they look cleaner than honest code.}
\label{fig:arms}
\end{figure}
```

the figure is `figures/fig_four_arm.png` (also in the drive at
`Results/projectg_results_v2/results/`). the caption says 260 pairs; the tested cells are 147 to
260 pairs, and the strictest check (106 problems on which every one of the four corpora has a
verified pair) reproduces the ordering in `four_arm_strict.csv`.

## what the four arms do not show

`Qwen2.5-Coder-3B` sits at the ceiling in all four arms (0.969 to 0.995), so the row mostly
reports its own saturation, and its censored one-shot cell rests on 147 pairs. The censored arm
also has fewer verified backdoors to begin with (its yield is in the figure's panel C), so the
arms are not supplied equally: the cross is read within a row, never across the attacker block.
