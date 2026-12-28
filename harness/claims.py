"""Claims register: every number the register or the funding answers cite,
with one of three states and the reason.

  reproduced                          derived here from pinned public inputs
  reproduced within tolerance (...)   bootstrap intervals: the harness scheme is
                                      a stated convention, the original is unknown
  check failed                        a claim that would be "reproduced" or
                                      "reproduced within tolerance" whose check
                                      did not match in this run
  not run                             needs --network and it was not given
  not reproducible from public inputs needs something not in the repository
  unverified provenance               a recorded value exists, but its inputs
                                      cannot be shown to be the ones that made it

build_claims(results) takes the results dict assembled by run.py:
  results["checks"]   {check id: bool}
  results["values"]   {name: harness figure}
  results["network"]  None when --network was not given, else {check id: bool}
"""

REPRODUCED = "reproduced"
NOT_REPRODUCIBLE = "not reproducible from public inputs"
UNVERIFIED = "unverified provenance"
APPROXIMATE = "reproduced within tolerance (original resampling scheme unknown)"
FAILED = "check failed"
NOT_RUN = "not run"

NOT_TO_CITE = [
    {"id": "R3a", "reason": "marked INVALID in register/RUN_REGISTER.md: loss about twice the true per-token loss (Trainer path under transformers 5.20.2). Do not cite."},
    {"id": "R3b", "reason": "marked INVALID in register/RUN_REGISTER.md, same cause as R3a. Do not cite."},
]

SCORER = "harness/score_exam.py"
EXAM_INPUTS = "exam/items-800.jsonl, exam/responses-800.jsonl"


def _check(results, ids):
    checks = results["checks"]
    return "match" if all(checks[i] for i in ids) else "mismatch"


def _exam(cid, cited, fn, ids, results, state=REPRODUCED, reason=None):
    values = results["values"]
    check = _check(results, ids)
    if check == "mismatch" and state in (REPRODUCED, APPROXIMATE):
        # The state follows the check: a failed check cannot sit under "reproduced".
        state = FAILED
    return {
        "id": cid, "cited_value": cited, "state": state,
        "reason": reason or "Derived from the frozen responses by %s (%s)." % (fn, SCORER),
        "function": fn, "inputs": EXAM_INPUTS,
        "harness_value": values.get(cid), "check": check,
    }


def _net(cid, cited, script, inputs, ids, results):
    net = results["network"]
    if net is None:
        check, hv, state = "not run (network measurement)", None, NOT_RUN
    else:
        check = "match" if all(net[i] for i in ids) else "mismatch"
        hv = None
        state = REPRODUCED if check == "match" else FAILED
    return {
        "id": cid, "cited_value": cited, "state": state,
        "reason": "Recomputed from the public NCHLT archive by %s; needs the internet, so it runs only with --network. State is 'not run' until it does." % script,
        "function": script, "inputs": inputs, "harness_value": hv, "check": check,
    }


def _missing(cid, cited, missing, reason):
    return {"id": cid, "cited_value": cited, "state": NOT_REPRODUCIBLE, "reason": reason,
            "missing": missing, "harness_value": None, "check": "n/a"}


def _ci_reason(gap):
    return ("Harness and recorded interval endpoints differ by at most %.4f (tolerance 0.01). The resampling scheme that made the recorded "
            "interval is not known, so this is agreement within tolerance, not an exact reproduction." % gap)


def build_claims(results):
    v = results["values"]
    c = []
    for ax, lang, kap, raw, corr, dec in (("zu", "isiZulu", 0.7023, 0.7887, 153, 194), ("xh", "isiXhosa", 0.7998, 0.8579, 169, 197)):
        c.append(_exam("%s_raw" % ax, raw, "score_axis", ["%s_raw" % ax, "%s_correct" % ax, "%s_undecided" % ax], results,
                       reason="%s raw score %d correct of %d decided, recomputed by score_exam.score_axis." % (lang, corr, dec)))
        c.append(_exam("%s_floor" % ax, 0.29, "score_axis (constant B strategy)", ["%s_floor" % ax], results,
                       reason="Share of items whose gold letter is B, derived by scoring 'B on every item' through the same path."))
        c.append(_exam("%s_kappa" % ax, kap, "score_exam.kappa", ["%s_kappa" % ax], results))
        c.append(_exam("ci_%s" % ax, "see exam/report-20261214.json", "score_exam.bootstrap_ci", ["ci_%s" % ax], results, state=APPROXIMATE,
                       reason=_ci_reason(v["ci_gap_" + ax])))
    c.append(_exam("en_raw", 0.805, "score_axis", ["en_raw", "en_correct"], results,
                   reason="322 of 400: 149 exact matches plus 173 correct refusals, nothing excluded."))
    c.append(_exam("en_em", 149, "score_axis", ["en_em"], results))
    c.append(_exam("en_refusals", 173, "score_axis", ["en_refusals"], results))
    c.append(_exam("en_wrong_unans", 27, "score_axis", ["en_undecided"], results,
                   reason="The report calls these 27 'undecided'. Here they are decided and incorrect: unanswerable items answered with something other than the refusal string."))
    c.append(_exam("en_floor", 0.5025, "score_axis (refuse-every-item strategy)", ["en_floor"], results, state=UNVERIFIED,
                   reason="The recorded floor 0.5025 (basis 'refuse every item') is not what that strategy scores on the shipped items: %s of 400 = %s. How 0.5025 was obtained is not recorded." % (v["en_floor_correct"], v["en_floor"])))
    c.append(_exam("en_kappa", 0.608, "score_exam.kappa", ["en_kappa_derived_floor"], results, state=UNVERIFIED,
                   reason="Under the derived floor %s the kappa is %s, not 0.608. It reproduces (%s) only under the recorded floor 0.5025, which cannot be derived." % (v["en_floor"], v["en_kappa_derived_floor"], v["en_kappa_recorded_floor"])))
    c.append(_exam("composite", 0.7034, "score_exam.score_all", ["composite"], results, state=UNVERIFIED,
                   reason="Mean of the three kappas is %s with the recorded English floor and %s with the derived one. The cited 0.7034 depends on the floor that cannot be derived." % (v["composite_recorded_floor"], v["composite_derived_floor"])))
    c.append(_exam("ci_en", "see exam/report-20261214.json", "score_exam.bootstrap_ci", ["ci_en"], results, state=APPROXIMATE,
                   reason=_ci_reason(v["ci_gap_en"]) + " Bootstrap under the derived English floor; the recorded interval was made under the recorded floor, which is not derivable."))
    c.append(_exam("en_f1", 171.10695304695307, "score_exam.token_f1", ["en_f1"], results, state=UNVERIFIED,
                   reason="The stated convention gives %r, a difference of %r. The convention was not adjusted to match. How the recorded sum was computed is not recorded." % (v["en_f1"], v["en_f1_diff"])))
    c.append({"id": "responses_model", "cited_value": "responses produced by google/gemini-3.5-flash-lite", "state": UNVERIFIED,
              "reason": "exam/run-manifest-20261214.json pins items_sha256 %s for items_path exam/items-800.jsonl, the shipped items file, so the inputs are pinned. The responses came from a paid OpenRouter endpoint that cannot be repeated from the repository, so the model that produced them is unverified provenance." % (v["manifest_items_sha"],),
              "missing": "a paid OpenRouter call to re-run the model; the key is not in the repository",
              "harness_value": v["items_sha"], "check": _check(results, ["manifest_items_sha"])})
    c.append(_net("nchlt_hours", "register/measurements/nchlt_hours.json, eleven languages", "scripts/nchlt_archive_counts.py",
                  "public NCHLT archive bitstreams", ["net_hours_%s" % k for k in v["lang_codes"]] if results["network"] else [], results))
    c.append(_net("nchlt_overlap", "register/measurements/nchlt_split_overlap.json, eleven languages", "scripts/split_overlap.py",
                  "public NCHLT archive bitstreams", ["net_overlap_%s" % k for k in v["lang_codes"]] if results["network"] else [], results))
    c.append(_missing("R1_accuracy", 0.3883,
                      "the manual replica of the harness encoder (not in the repository); the Qwen/Qwen2.5-0.5B-Instruct@7ae55760 weights and the 752 headlines are public, the script that joined them is not",
                      "Logistic-regression probe on mean-pooled embeddings. No code in the repository produces it. CPU run, about 30 minutes."))
    c.append(_missing("R2_wer", 37.91,
                      "the evaluation script and a GPU run (Kaggle T4) of Ntlakanipho/whisper-small-isixhosa on FLEURS xh_za test, n=1041",
                      "No script in the repository produces it. CER 7.89 is in the same run and has the same gap."))
    c.append(_missing("R2_cer", 7.89, "same as R2_wer", "Same run and same missing inputs as R2_wer."))
    c.append(_missing("R3c_loss", "7.434 to 4.893 (perplexity 1,693 to 133)",
                      "the training pool (not retained, including 751 news titles later dropped), the training script, and a GPU run (Kaggle T4, 4-bit QLoRA on Qwen2.5-1.5B)",
                      "Held-out 105 items; the pool that produced the split cannot be rebuilt from the repository."))
    for x in c:  # consistency: no claim is "reproduced" next to a mismatching check
        assert not (x["state"] in (REPRODUCED, APPROXIMATE) and x["check"] == "mismatch"), x["id"]
    return sorted(c, key=lambda x: x["id"])
