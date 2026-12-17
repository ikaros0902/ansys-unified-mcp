Feature: ANSYS Unified MCP Core Guardrails and Honest Provenance
  As an engineering automation operator
  I want path boundaries, license queues, dual-track provenance, and synthetic refusals enforced
  So that offline approximations never masquerade as verified commercial solver outputs

  Rule: Path guard blocks restricted paths and permits safe repository paths
    Scenario Outline: Enforce declarative path access restrictions
      Given a runtime security permission gate
      When evaluating path "<target_path>" for "<access_type>" access
      Then the path check outcome should be "<outcome>"

      Examples:
        | target_path                                | access_type | outcome |
        | pyproject.toml                             | read        | allowed |
        | .env.example                               | read        | allowed |
        | .env                                       | read        | blocked |
        | .env.local                                 | read        | blocked |
        | secrets/license.lic                        | read        | blocked |
        | .ssh/id_rsa                                | read        | blocked |
        | ../../../../../Windows/System32/cmd.exe    | read        | blocked |

  Rule: License scheduler queues busy concurrent requests while preserving human buffer
    Scenario: Reject non-waiting request when human buffer would be violated
      Given a mock license scheduler for feature "ane3fl" with 2 total tokens and human buffer 1
      And an active job "job_existing" holds 1 token of "ane3fl"
      When job "job_busy" requests "ane3fl" without waiting
      Then license acquisition fails with LicenseUnavailableError

    Scenario: Queue waiting request while busy and succeed after lease release
      Given a mock license scheduler for feature "ane3fl" with 2 total tokens and human buffer 1
      And an active job "job_existing" holds 1 token of "ane3fl"
      When "job_existing" releases its lease asynchronously after 0.15 seconds
      And job "job_queued" requests "ane3fl" with waiting enabled and timeout 2.0 seconds
      Then license acquisition succeeds with an active lease for "job_queued"

  Rule: Dual-track drivers report honest execution mode and traceability metadata
    Scenario: Offline dual-track driver never masks benchmark fallback as native solver
      Given a dual-track driver whose native binary is unavailable
      And a caller payload claiming execution_mode "native_solver"
      When backend metadata is attached with default arguments
      Then metadata execution_mode is "benchmark_fallback"
      And metadata native_solver_available is False
      And metadata result_source is "analytical_benchmark"
      And metadata backend_notice warns against commercial sign-off
      And metadata includes non-empty trace_id, ansys_version, and sdk_versions

    Scenario: Online dual-track driver defaults force_benchmark to False for native solver results
      Given a dual-track driver whose native binary is available
      And a native solver result payload
      When backend metadata is attached with default arguments
      Then metadata execution_mode is "native_solver"
      And metadata native_solver_available is True
      And metadata result_source is "commercial_solver"
      And metadata includes non-empty trace_id, ansys_version, and sdk_versions

    Scenario: Online dual-track driver respects explicit force_benchmark=True
      Given a dual-track driver whose native binary is available
      And a native solver result payload
      When backend metadata is attached with force_benchmark=True
      Then metadata execution_mode is "benchmark_fallback"
      And metadata backend_notice warns against commercial sign-off

  Rule: Icepak refuses offline synthetic execution unless explicitly authorized
    Scenario: Icepak rejects unlicensed run when allow_synthetic is False
      Given no local ANSYS Icepak binary is installed
      When Icepak job preparation runs with allow_synthetic=False
      Then SolverDriverError is raised mentioning "allow_synthetic"
      When the Icepak MCP tool runs with allow_synthetic=False
      Then the tool response returns ok=False and mentions "allow_synthetic"

    Scenario: Icepak marks synthetic artifacts when allow_synthetic is True
      Given no local ANSYS Icepak binary is installed
      When the Icepak MCP tool runs with allow_synthetic=True
      Then the tool response returns ok=True with is_synthetic=True and result_source="synthetic"
