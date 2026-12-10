-- Meta-theorems (README §10). Release gate: every theorem here must be proved
-- with none of the escape hatches banned by README §10 rule 2. The print-out at the bottom shows what each one rests on.

import Howzat.Laws.Rule

namespace Howzat

/-! ## Helper lemmas: what each runs step can and cannot return -/

-- `award` never changes the outcome it is given; it only fills in the runs.
theorem award_outcome {f : Facts} {d : Delivery} {o o' : Outcome} {n : Nat} {t tr : Trace} {r : Runs}
    (h : award f d o n t = .ruling o' r tr) : o' = o := by
  unfold award at h
  split at h <;> (try split at h) <;> simp_all

-- On a no ball, `award` always includes the 1-run no-ball penalty.
theorem award_noBall_penalty {f : Facts} {o o' : Outcome} {n : Nat} {t tr : Trace} {r : Runs}
    (h : award f .noBall o n t = .ruling o' r tr) : r.noBallPenalty = 1 := by
  unfold award at h
  cases hsrc : sourceOf f
  · simp [hsrc, allocate, noBallRuns] at h
    rw [← h.2.1]
  · simp [hsrc, allocate, noBallRuns] at h
    rw [← h.2.1]
  · cases hp : f.oracle.strikerPlayedOrAvoided with
    | none => simp [hsrc, hp] at h
    | some v =>
      cases v
      · simp [hsrc, hp, penaltyOnly] at h
        rw [← h.2.1]
      · simp [hsrc, hp, allocate, noBallRuns] at h
        rw [← h.2.1]

-- Not out: the outcome stays not out.
theorem notOutRuns_outcome {f : Facts} {d : Delivery} {t tr : Trace} {o : Outcome} {r : Runs}
    (h : notOutRuns f d t = .ruling o r tr) : o = .notOut := by
  unfold notOutRuns at h
  split at h
  · simp at h
  · split at h
    · simp at h
    · exact award_outcome h

-- Not out on a no ball: the penalty is there.
theorem notOutRuns_noBall_penalty {f : Facts} {t tr : Trace} {o : Outcome} {r : Runs}
    (h : notOutRuns f .noBall t = .ruling o r tr) : r.noBallPenalty = 1 := by
  unfold notOutRuns at h
  split at h
  · simp at h
  · split at h
    · simp at h
    · exact award_noBall_penalty h

-- Run out: the outcome is a run out (of some batter).
theorem runOutRuns_outcome {f : Facts} {d : Delivery} {t tr : Trace} {o : Outcome} {r : Runs}
    (h : runOutRuns f d t = .ruling o r tr) : ∃ b, o = .out .runOut b := by
  unfold runOutRuns at h
  split at h
  · exact ⟨_, award_outcome h⟩
  all_goals simp at h

-- Run out on a no ball: the penalty is there.
theorem runOutRuns_noBall_penalty {f : Facts} {t tr : Trace} {o : Outcome} {r : Runs}
    (h : runOutRuns f .noBall t = .ruling o r tr) : r.noBallPenalty = 1 := by
  unfold runOutRuns at h
  split at h
  · exact award_noBall_penalty h
  all_goals simp at h

-- Out (not run out): the striker is out by exactly that mode.
theorem outRuns_outcome {d : Delivery} {m : Dismissal} {t tr : Trace} {o : Outcome} {r : Runs}
    (h : outRuns d m t = .ruling o r tr) : o = .out m .striker := by
  cases d <;> simp [outRuns, penaltyOnly] at h <;> exact h.1.symm

-- If the appeal step gives "out by mode m", the dismissal step said "out by mode m".
theorem appealStep_out {f : Facts} {d : Delivery} {m : Dismissal} {b : Batter} {r : Runs} {t : Trace}
    (h : appealStep f d = .ruling (.out m b) r t) :
    ∃ m' t', dismissalVerdict f d m' = .out m t' := by
  unfold appealStep at h
  cases hm : f.appealedMode with
  | none =>
    simp only [hm] at h
    exact absurd (notOutRuns_outcome h) (by simp)
  | some m' =>
    simp only [hm] at h
    cases hv : dismissalVerdict f d m' with
    | out mode t' =>
      cases mode
      case runOut =>
        simp only [hv] at h
        obtain ⟨b', hb⟩ := runOutRuns_outcome h
        cases hb
        exact ⟨m', t', hv⟩
      all_goals
        simp only [hv] at h
        cases outRuns_outcome h
        exact ⟨m', t', hv⟩
    | notOut t' =>
      simp only [hv] at h
      exact absurd (notOutRuns_outcome h) (by simp)
    | needInfo xs => simp [hv] at h
    | judgmentCall fld t' => simp [hv] at h

-- On a no ball, every ruling from the appeal step includes the penalty.
theorem appealStep_noBall_penalty {f : Facts} {o : Outcome} {r : Runs} {t : Trace}
    (h : appealStep f .noBall = .ruling o r t) : r.noBallPenalty = 1 := by
  unfold appealStep at h
  cases hm : f.appealedMode with
  | none =>
    simp only [hm] at h
    exact notOutRuns_noBall_penalty h
  | some m' =>
    simp only [hm] at h
    cases hv : dismissalVerdict f .noBall m' with
    | out mode t' =>
      cases mode
      case runOut =>
        simp only [hv] at h
        exact runOutRuns_noBall_penalty h
      all_goals
        simp only [hv] at h
        simp [outRuns, penaltyOnly] at h
        rw [← h.2.1]
    | notOut t' =>
      simp only [hv] at h
      exact notOutRuns_noBall_penalty h
    | needInfo xs => simp [hv] at h
    | judgmentCall fld t' => simp [hv] at h

-- If the ball was already dead, any ruling is not out, and its runs come from `notOutRuns`.
theorem deadRuling_ruling {f : Facts} {o : Outcome} {r : Runs} {t : Trace}
    (h : deadRuling f = .ruling o r t) :
    o = .notOut ∧ ∃ d, f.delivery = some d ∧ notOutRuns f d (deadCite f) = .ruling o r t := by
  unfold deadRuling at h
  cases hd : f.delivery with
  | none => cases hc : completedRuns f <;> simp [hd, hc] at h
  | some d =>
    simp only [hd] at h
    exact ⟨notOutRuns_outcome h, d, rfl, h⟩

-- If `rule` gives a ruling and the ball was not dead, it came from the appeal step.
theorem rule_live {f : Facts} {d : Delivery} {o : Outcome} {r : Runs} {t : Trace}
    (hd : f.delivery = some d) (hs : ballState f ≠ .dead)
    (h : rule f = .ruling o r t) : appealStep f d = .ruling o r t := by
  unfold rule at h
  split at h
  · contradiction
  · simpa [livePath, hd] using h
  · split at h <;> simp at h

-- On a no ball the dismissal step can only give out as a run out.
theorem noBall_verdict_out {f : Facts} {m m' : Dismissal} {t : Trace}
    (h : dismissalVerdict f .noBall m' = .out m t) : m = .runOut := by
  rcases ha : f.attemptingRun with _ | _ | _ <;>
    cases m' <;>
    simp_all [dismissalVerdict, allowedOnNoBall, modeVerdict, stumpedVerdict, runOutVerdict,
              Verdict.cite]

-- On a wide the dismissal step can only give out stumped or run out.
theorem wide_verdict_out {f : Facts} {m m' : Dismissal} {t : Trace}
    (h : dismissalVerdict f .wide m' = .out m t) : m = .stumped ∨ m = .runOut := by
  rcases ha : f.attemptingRun with _ | _ | _ <;>
    cases m' <;>
    simp_all [dismissalVerdict, allowedOnWide, modeVerdict, stumpedVerdict, runOutVerdict,
              Verdict.cite]

/-! ## The four required meta-theorems (README §10) -/

-- L21.17: a no ball can never give out bowled, caught, LBW, stumped or hit wicket.
theorem noBall_restricts_dismissal
    (f : Facts) (m : Dismissal) (b : Batter) (r : Runs) (t : Trace)
    (hd : f.delivery = some .noBall)
    (h : rule f = .ruling (.out m b) r t) :
    m ≠ .bowled ∧ m ≠ .caught ∧ m ≠ .lbw ∧ m ≠ .stumped ∧ m ≠ .hitWicket := by
  cases hs : ballState f
  · obtain ⟨m', t', hv⟩ := appealStep_out (rule_live hd (by simp [hs]) h)
    simp [noBall_verdict_out hv]
  · simp only [rule, hs] at h
    exact absurd (deadRuling_ruling h).1 (by simp)
  · obtain ⟨m', t', hv⟩ := appealStep_out (rule_live hd (by simp [hs]) h)
    simp [noBall_verdict_out hv]

-- L22.9: on a wide the only possible dismissals are hit wicket, stumped, run out or obstructing.
theorem wide_restricts_dismissal
    (f : Facts) (m : Dismissal) (b : Batter) (r : Runs) (t : Trace)
    (hd : f.delivery = some .wide)
    (h : rule f = .ruling (.out m b) r t) :
    m = .hitWicket ∨ m = .stumped ∨ m = .runOut ∨ m = .obstructing := by
  cases hs : ballState f
  · obtain ⟨m', t', hv⟩ := appealStep_out (rule_live hd (by simp [hs]) h)
    rcases wide_verdict_out hv with h1 | h1 <;> simp [h1]
  · simp only [rule, hs] at h
    exact absurd (deadRuling_ruling h).1 (by simp)
  · obtain ⟨m', t', hv⟩ := appealStep_out (rule_live hd (by simp [hs]) h)
    rcases wide_verdict_out hv with h1 | h1 <;> simp [h1]

-- L20.1.1: if the ball was already dead, any ruling is not out.
theorem deadBall_no_dismissal
    (f : Facts) (o : Outcome) (r : Runs) (t : Trace)
    (hb : f.ballDeadBefore = some .dead)
    (h : rule f = .ruling o r t) :
    o = .notOut := by
  simp only [rule, ballState, hb] at h
  exact (deadRuling_ruling h).1

-- L21.14: on a no ball, every ruling includes the 1-run no-ball penalty,
-- even if the ball later became dead (the penalty is awarded the moment no ball is called).
theorem noBall_penalty_always_scored
    (f : Facts) (o : Outcome) (r : Runs) (t : Trace)
    (hd : f.delivery = some .noBall)
    (h : rule f = .ruling o r t) :
    r.noBallPenalty = 1 := by
  cases hs : ballState f
  · exact appealStep_noBall_penalty (rule_live hd (by simp [hs]) h)
  · simp only [rule, hs] at h
    obtain ⟨_, d, hd', h'⟩ := deadRuling_ruling h
    rw [hd] at hd'
    cases hd'
    exact notOutRuns_noBall_penalty h'
  · exact appealStep_noBall_penalty (rule_live hd (by simp [hs]) h)

-- Release gate: each line must list no axioms beyond propext / Classical.choice / Quot.sound.
#print axioms noBall_restricts_dismissal
#print axioms wide_restricts_dismissal
#print axioms deadBall_no_dismissal
#print axioms noBall_penalty_always_scored

end Howzat
