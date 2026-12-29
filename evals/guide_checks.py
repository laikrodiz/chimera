"""Optional early feedback on guide changes. Full acceptance still uses finish."""

import io
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (
    "test_reading2231.Reading.test_select_context_without_skipping_governing_records",
    "test_reading2231.Reading.test_small_change_does_not_require_opening_the_full_manual",
    "test_reading2231.Reading.test_jobs_stay_independently_usable_and_keep_real_handoffs",
    "test_journeys223.Journeys.test_make_looks_for_real_use_evidence_before_it_plans",
    "test_journeys223.Journeys.test_saving_a_trial_depends_on_authority",
    "test_preview223.Preview223.test_01_installed_preview_separates_open_choice_settled_request_and_explicit_count",
    # Skill layout, links, and generated route tables
    "test_engine.Package.test_common_routes_in_routing_reference_resolve",
    "test_engine.Package.test_doctor_healthy_warnings_and_errors",
    "test_v130.Chimera130Tests.test_all_playbook_leaves_are_reachable_and_stubs_resolve",
    "test_v130.Chimera130Tests.test_v134_design_shapes_anti_slop_and_router_eval_offline",
    "test_v130.Chimera130Tests.test_v136_intent_gate_top_of_skill_and_verifier_observe_guards",
    "test_v130.Chimera130Tests.test_v137_narration_lines_default_verifier_and_code_coverage",
    "test_skills222.ProductSkills222.test_01_front_door_reaches_all_five_jobs_and_preserves_installer_and_budget",
    "test_skills222.ProductSkills222.test_02_each_job_defines_distinct_output_stop_boundary_and_safeguards",
    "test_v171.Efficiency.test_installed_startup_and_routes",
    "test_v171.Efficiency.test_engineering_rules_are_in_installed_startup",
    "test_v171.Efficiency.test_route_selection_precedes_task_creation",
    "test_v171.Efficiency.test_doctor_checks_playbooks_in_routing_reference",
    "test_v240.Release.test_route_table_is_generated_from_engine",
    # Lead decomposition, startup, handoff, prototyping, and reporting guarantees
    "test_v180.Streamlining.test_lead_owns_discovery_and_records_without_changing_authority",
    "test_v180.Streamlining.test_installed_instructions_are_consistent",
    "test_v180.Streamlining.test_installed_route_evidence_matches_engine",
    "test_v181.LeanExecution.test_planning_precedes_scheduling_even_for_a_single_lead",
    "test_v182.Startup.test_small_path_needs_no_recorded_procedure",
    "test_v182.Startup.test_lead_can_reach_all_steps_without_reading_whole_guides",
    "test_v182.Startup.test_verifier_has_an_independent_entry_point",
    "test_v190.Regression.test_mixed_workflows_and_handoffs_have_one_source_of_truth",
    "test_v2100.Storage.test_helper_is_manual_install_only_and_not_in_main_instructions",
    "test_v2111.CommandDecisions.test_starter_and_maintenance_guidance_cover_both_choices",
    "test_v2121.Acceptance.test_lead_can_avoid_duplicate_work_from_the_selected_sections",
    "test_v213_batch.BatchCollect.test_installed_instructions_share_command_not_checks",
    "test_v242.Communication.test_next_action_and_guidance_are_reachable_in_the_installed_copy",
    "test_v281.LeadReports.test_only_the_lead_needs_the_table_instructions",
    "test_v281.LeadReports.test_progress_uses_recorded_work_without_extra_actions",
    "test_v281.LeadReports.test_final_reply_is_self_contained_even_when_progress_is_hidden",
    "test_v281.LeadReports.test_next_action_and_expected_result_come_before_the_last_table",
    "test_v290.Adoption.test_skill_waits_for_the_human_in_the_same_chat",
    # Acceptance guide contracts (no signed release inputs or validation docs)
    "test_guides.Guides.test_submit_example_is_accepted_and_needs_review",
    "test_guides.Guides.test_delivery_is_separate_from_local_cleanup",
    "test_guides.Guides.test_route_keeps_section_context",
    "test_guides.Guides.test_installed_shortcuts_keep_their_conditions",
    "test_procedures.Procedures.test_effort_guidance_is_reachable_without_extra_setup",
    "test_procedures.Procedures.test_steering_links_reach_the_named_rules",
    "test_procedures.Procedures.test_automation_stays_selective",
    "test_design219.CheckDesign.test_classification_before_execution",
    "test_discovery.Discovery.test_both_plan_forms_and_real_options",
    "test_review218.ReviewConvergence.test_guidance_separates_plan_repair_from_amendment",
    "test_delivery.Destination.test_reference_is_not_a_permission",
    "test_snapshot.Snapshots.test_own_suites_share_neither_results_nor_the_report",
)


if __name__ == "__main__":
    os.environ["CHIMERA_OFFLINE"] = "1"
    sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "tests"), str(ROOT / "tests/acceptance"), str(ROOT / "engine")]
    from regress import Measured, report

    problems = []
    def note(event, name, reason=None):
        if event == "problem":
            problems.append((name, reason))

    Measured.note = staticmethod(note)
    suite = unittest.TestLoader().loadTestsFromNames(TARGETS)
    result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Measured).run(suite)
    if problems or result.testsRun != len(set(TARGETS)) or not result.wasSuccessful():
        report(problems or [("guides", "incomplete test selection")])
    print(f"Guide checks passed ({result.testsRun}). Advisory only.")
