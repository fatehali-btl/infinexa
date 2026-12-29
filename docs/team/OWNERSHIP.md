# Who owns which files

<!-- Made by scripts/team.py from docs/team/roles. Change the role, then run: python scripts/team.py write -->

The most exact path counts. `python scripts/team.py for <files>` answers it for single files. The owner of a file repairs it and is asked when others need a change in it.

| Paths | Owner |
|---|---|
| `docs/sdlc/ROADMAP.md`<br>`docs/sdlc/PRODUCT_REQUIREMENTS.md`<br>`docs/sdlc/MASTER_PLAN.md`<br>`docs/sdlc/GAP_MATRIX.md`<br>`docs/sdlc/FEATURE_PARITY.md` | [Product Manager](roles/01-product-manager.md) |
| `docs/sdlc/FUNCTIONAL_REQUIREMENTS.md`<br>`docs/sdlc/NON_FUNCTIONAL_REQUIREMENTS.md`<br>`docs/sdlc/ACCEPTANCE_CRITERIA.md`<br>`docs/testing/TEST_CASES.md` | [Business Analyst](roles/02-business-analyst.md) |
| `docs/architecture/**`<br>`docs/decisions/**`<br>`tests/test_architecture.py` | [Solution Architect](roles/03-solution-architect.md) |
| `docs/team/**`<br>`docs/sdlc/BACKLOG.md`<br>`docs/sdlc/CURRENT_SPRINT.md`<br>`AGENTS.md`<br>`CLAUDE.md`<br>`docs/engineering/**`<br>`.gitignore`<br>`.gitattributes`<br>`scripts/rules.py`<br>`scripts/team.py`<br>`scripts/task.py` | [Technical Lead](roles/04-technical-lead.md) |
| `docs/architecture/DESIGN_SYSTEM.md`<br>`docs/architecture/UI_ARCHITECTURE.md` | [UI/UX Designer](roles/05-ui-ux-designer.md) |
| `web/**` | [Frontend Engineer](roles/06-frontend-engineer.md) |
| `src/infinexa/server/**`<br>`src/infinexa/app/**`<br>`src/infinexa/domain/**`<br>`src/infinexa/ui/**`<br>`tests/**` | [Backend Engineer](roles/07-backend-engineer.md) |
| `src/infinexa/ai/**`<br>`src/infinexa/app/conversation.py`<br>`src/infinexa/app/context.py`<br>`src/infinexa/app/answers.py`<br>`src/infinexa/app/assistant.py`<br>`src/infinexa/app/corrections.py`<br>`src/infinexa/app/discovery.py`<br>`src/infinexa/app/suggestions.py`<br>`tests/test_ai.py`<br>`tests/test_streaming.py`<br>`tests/test_recall.py`<br>`tests/long_chats.py` | [AI Engineer](roles/08-ai-engineer.md) |
| `src/infinexa/engine/**`<br>`src/infinexa/scheduling/**`<br>`src/infinexa/agent/executor.py`<br>`src/infinexa/agent/bindings.py`<br>`src/infinexa/agent/review.py`<br>`src/infinexa/persistence/runs.py`<br>`src/infinexa/persistence/recovery.py`<br>`src/infinexa/persistence/record_starts.py`<br>`src/infinexa/domain/workflow.py`<br>`src/infinexa/domain/validation.py`<br>`tests/test_engine.py`<br>`tests/test_scheduling.py`<br>`tests/test_starts.py`<br>`tests/test_record_starts.py`<br>`tests/test_recovery.py`<br>`tests/test_n8n_live.py`<br>`scripts/dev_n8n.py` | [Automation Engineer](roles/09-automation-engineer.md) |
| `src/infinexa/extensions/**`<br>`src/infinexa/kernel/mcp.py`<br>`src/infinexa/domain/capabilities.py`<br>`src/infinexa/agent/operations/declared.py`<br>`scripts/service_desk.py`<br>`tests/test_extensions.py`<br>`tests/test_mcp.py` | [Integration Engineer](roles/10-integration-engineer.md) |
| `src/infinexa/persistence/**`<br>`tests/test_older.py`<br>`tests/test_backups.py`<br>`tests/test_copies.py` | [Database Engineer](roles/11-database-engineer.md) |
| `src/infinexa/kernel/**`<br>`src/infinexa/agent/**`<br>`src/infinexa/app/agent_client.py`<br>`src/infinexa/__main__.py`<br>`src/infinexa/__init__.py`<br>`src/infinexa/self_check.py`<br>`src/infinexa/brand.json`<br>`src/infinexa/brand.py`<br>`tests/test_process.py`<br>`tests/test_guard.py`<br>`tests/test_lifecycle.py`<br>`scripts/check_lifecycle.py`<br>`scripts/check_window.py`<br>`scripts/program_log.py` | [Desktop and Platform Engineer](roles/12-platform-engineer.md) |
| `docs/architecture/SECURITY_ARCHITECTURE.md`<br>`docs/sdlc/RISK_REGISTER.md` | [Security Engineer](roles/13-security-engineer.md) |
| `docs/testing/TEST_RESULTS.md`<br>`docs/testing/TEST_STRATEGY.md`<br>`docs/testing/REGRESSION_MATRIX.md`<br>`docs/testing/INTERACTIVE.md` | [Functional QA Engineer](roles/14-functional-qa.md) |
| `scripts/gallery.py`<br>`scripts/gallery.html`<br>`scripts/screenshots.py`<br>`web/e2e/looks.spec.ts`<br>`web/e2e/sizes.spec.ts`<br>`web/e2e/pictures.ts` | [Visual and Accessibility QA Engineer](roles/15-visual-qa.md) |
| `scripts/benchmark.py`<br>`docs/testing/PERFORMANCE_BASELINE.md`<br>`docs/testing/performance.json`<br>`web/e2e/measure.spec.ts` | [Performance Engineer](roles/16-performance-engineer.md) |
| `packaging/**`<br>`requirements/**`<br>`pyproject.toml`<br>`scripts/**`<br>`.github/**`<br>`dev.ps1`<br>`poc/**`<br>`tests/test_setup.py`<br>`tests/conftest.py`<br>`web/package.json`<br>`web/package-lock.json` | [DevOps and Build Engineer](roles/18-devops-engineer.md) |
| `docs/**`<br>`README.md`<br>`scripts/catalogue.py` | [Technical Documentation Engineer](roles/19-documentation-engineer.md) |
| `docs/sdlc/RELEASE_CHECKLIST.md`<br>`docs/progress/CHANGELOG.md`<br>`docs/progress/BLOCKERS.md` | [Release Manager](roles/20-release-manager.md) |
