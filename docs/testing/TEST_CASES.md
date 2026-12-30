# Test cases: the 25 required scenarios

"Live" means with a real n8n. "Simulated" means a stand-in for an outside service. The rest is real on this computer.

| ID | Scenario | Tests | Kind |
|---|---|---|---|
| TC-01 | Conversation survives a restart | `test_a_conversation_and_settings_survive_a_restart` | Real |
| TC-02 | Request with missing details | `test_a_folder_that_the_user_never_named_is_asked_for` | Simulated AI |
| TC-03 | Answer questions in a form | `test_from_words_to_a_result` | Real, built-in guide |
| TC-04 | Edit a proposal | `test_the_list_and_the_diagram_edit_one_workflow` | Real |
| TC-05 | Reject | `test_a_rejected_automation_asks_again_only_after_a_change` | Real |
| TC-06 | Approve after editing | Same, `test_a_change_after_approval_needs_a_new_one` | Real |
| TC-07 | Five reverse merges | `test_five_repositories_of_every_kind`, `test_1_five_repositories` | Real, live |
| TC-08 | Skip a repository with open changes | Same | Real, live |
| TC-09 | Merge conflict | Same, `test_a_conflict_is_explained_and_can_be_seen` | Real, live |
| TC-10 | Scheduled backup | `test_a_schedule_starts_once_even_after_a_restart`, `test_2_n8n_keeps_the_schedule_of_a_backup` | Real, live |
| TC-11 | File arrives | `test_files_that_arrive`, `test_3_a_file_arrives` | Real, live |
| TC-12 | Stop an answer | `test_stop_ends_an_answer_while_the_provider_is_silent`, `test_claude_code_can_be_stopped` | Simulated AI |
| TC-13 | Cancel a run | `test_cancel_stops_a_script_and_all_it_started`, `test_cancel_ends_the_script_and_the_execution` | Real, live |
| TC-14 | Killed during a run | `test_a_killed_process_is_replaced_and_the_result_is_unknown` | Real |
| TC-15 | n8n fails and returns | `test_zz_n8n_goes_away_and_comes_back` | Live |
| TC-16 | Schedule starts once | `test_a_schedule_starts_once_even_after_a_restart`, `test_a_schedule_that_n8n_owns_is_never_started_here` | Real |
| TC-17 | No second effect | `test_two_requests_at_once_have_one_effect`, `test_a_repeated_webhook_has_no_second_effect` | Real, live |
| TC-18 | Invalid A2UI | `test_invalid_a2ui_messages_are_refused`, `test_a_read_only_a2ui_surface_grows_while_it_streams` | Real |
| TC-19 | Keys apart and hidden | `test_secrets_of_two_profiles_are_apart_in_the_real_store`, `test_secrets_never_reach_the_history_or_a_provider` | Real |
| TC-20 | Work without n8n and AI | `test_the_guide_works_without_ai`, `test_zz_n8n_goes_away_and_comes_back` | Real, live. The network itself was not unplugged |
| TC-21 | Quit and start again | `test_the_whole_application_starts_once_and_ends_on_request`, `test_quit_records_what_it_stopped` | Real |
| TC-22 | Icon and identity | `test_the_icon_and_identity_are_our_own`, `scripts/check_window.py` | Real |
| TC-23 | Light and dark | `test_every_page_opens_in_both_themes_and_names_its_controls` | Real |
| TC-24 | Settings survive | `test_a_conversation_and_settings_survive_a_restart` | Real |
| TC-25 | Folder permissions | `test_a_work_folder_that_cannot_be_used_falls_back` | Real |

Scenario 4 of the proof, email to Jira and Teams: `test_4_a_simulated_mail_becomes_a_ticket_and_a_message`. n8n is real, the mail is a file, Jira
and Teams are a simulated site. `test_the_real_connector_creates_an_issue_in_a_simulated_site` uses the native GitHub and GitLab nodes.

## Scenarios of version 0.2 and later

| ID | Scenario | Tests | Kind |
|---|---|---|---|
| TC-31 | Five repositories, all 21 steps | [ACCEPTANCE_CRITERIA](../sdlc/ACCEPTANCE_CRITERIA.md#the-first-complete-journey) | Real |
| TC-32 | Monitor addresses every five minutes, report a slow one, add a chart in words | `monitoring.spec.ts` | Real HTTP on this computer |
| TC-33 | Workbook arrives: remove duplicates, split by department | `tables.spec.ts` | Real, with extension |
| TC-34 | Backup, applications | `others.spec.ts` | Real |
| TC-35 | Exception email → analysis → duplicate → question → ticket | `test_a_mail_becomes_a_ticket_only_once_and_only_with_a_yes` | Mail is a file, Jira is simulated |
| TC-36 | A combination that no code names | `others.spec.ts`, `test_requests_that_no_code_names` | Real |
| TC-37 | Something that is not possible is said | `others.spec.ts` | Real |
| TC-38 | Custom REST service: package, install, key, ticket, bad package | `service.spec.ts` | Service is simulated |
| TC-39 | Life of an extension | `test_extensions.py` | Real packages |
| TC-40 | Misuse of the server | `test_server.py` | Real |
| TC-41 | Keyboard, conflict of shortcuts, settings, unsaved changes | `shell.spec.ts` | Real |
| TC-43b | Every page with real content at five window sizes, light and dark: layout, width, sidebar, nothing cut off | `sizes.spec.ts` | Real |
| TC-42 | Every page in three themes and three sizes | `looks.spec.ts` | Real |
| TC-44 | The terminal, tool, editor, window or worker ends; schedules go on | `test_lifecycle.py`, `scripts/check_lifecycle.py` | Real |
| TC-46 | The background process is killed while no interface runs, during a run: one worker, one run for each minute, the cut off run is unknown and not repeated | `test_lifecycle.py`, `check_lifecycle.py alone` | Real |
| TC-47 | It is killed again and again: 5 new starts, then it stays ended until a person opens the program | `test_guard.py`, `check_lifecycle.py limit` | Real, and small stand-ins |
| TC-48 | Ended on purpose, also while the next one is awaited; Windows signs out | `test_lifecycle.py`, `test_guard.py`, `check_lifecycle.py` | Real. Signing out is simulated |
| TC-49 | Missed starts: minutes, days, caught up or skipped | `test_scheduling.py`, `check_lifecycle.py missed` | Real program, the time of the last start is set back |
| TC-50 | Lost between writing down a run and what was handled | `test_scheduling.py` | Simulated at exactly that place |
| TC-51 | Update between two builds of one version, again, cut off, failed, and back | `check_install.py --before` | Real |
| TC-45 | A log of the program with a fault fails its checks | `test_program_log.py` | Text of a real log |
| TC-52 | Two projects: chats, apps, runs, search, memory and knowledge do not turn up in the other one | `test_projects.py`, `projects.spec.ts` | Real database and server, built-in guide |
| TC-53 | An unknown result is settled by a person before anything is repeated | `test_projects.py` | The loss of the process is simulated in the ledger |
| TC-54 | Data converted by an update, and back | `test_copies.py`, `check_install.py --before` | Real |
| TC-55 | The first words are on the screen while the model waits at a gate, then a list, open code, a table | `streaming.spec.ts` | Real browser and server, simulated model with the real protocol |
| TC-56 | Stop before the first word, before the chat exists, and in the middle. The connection is closed, nothing arrives later | `streaming.spec.ts`, `test_streaming.py` | As TC-55 |
| TC-57 | Broken connection, limit of a subscription, no network in the browser | `streaming.spec.ts`, `test_streaming.py` | Simulated faults |
| TC-60 | The program is lost in the middle of an answer and started again: what had come is there, with the reason, and can be asked for again | `restart.spec.ts` | Real process, ended without a word |
| TC-61 | The gallery filters, enlarges, fills the screen and renews itself | `gallery.spec.ts` | Real page, made-up pictures |
| TC-58 | Two chats at once, a changed message, a message that could not be sent, marked text, scrolling, a phone | `streaming.spec.ts` | As TC-55 |
| TC-62 | An app as a step: approval of both, a change two levels down or while it waits, circles, stop, time limit, repeating, a lost worker, one answer for both runs | `test_other_app.py`, `nested.spec.ts` | Real engine, database, browser and a worker that is really ended |
| TC-63 | An app of either engine as a step of the other, and a stop across both | `test_n8n_live.py` | Real n8n |
| TC-64 | A step for each found row: limit, own results, repeating only failed ones, a question for each, a stop, a lost worker, equal rows | `test_found_rows.py`, `rows.spec.ts` | Real engine, database, files, browser and a worker that is really ended |
| TC-65 | A correction for a failed run: limits, no guess without AI, a model's proposal, rights, nothing applied by itself | `test_corrections.py`, `corrections.spec.ts` | Real engine, server and browser. The model is simulated |
| TC-66 | A backup: put back in an empty folder, no secrets inside, never overwrites, changed and foreign files, rights, a start that was cut off | `test_backups.py`, `backup.spec.ts` | Real server, background process, end and start, and browser |
| TC-68 | An app started by a record, for each of seven events: once, a crash in between, a restart, several at once, off and paused, deleted records, gone fields, circles, hidden apps | `test_record_starts.py`, `starts.spec.ts` | Real engine, server and browser |
| TC-69 | Going on after a correction: kept, changed, new, replaced and renumbered steps, rows, copies, an app inside, questions, unknown results, several clicks, a new run | `test_recovery.py`, `recovery.spec.ts` | Real engine, server and browser. Mail, ticket and request are simulated |
| TC-70 | Files in records: names in several writings, kinds, limits, rights, another workspace, deleting, nothing for a provider, a backup and a changed backup | `test_record_files.py`, `records.spec.ts` | Real server, database and browser |
| TC-67 | A long chat: what was said once, limits, files, one huge message | `test_ai.py`, `long.spec.ts` | Real server and browser. The model is simulated |
| TC-59 | Nothing there, loading, an error, hover, focus, tooltip, menu, a failed run | `moments.spec.ts` | Real failure of a website |
