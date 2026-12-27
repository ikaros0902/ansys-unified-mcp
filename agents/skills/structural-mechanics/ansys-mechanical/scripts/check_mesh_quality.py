# ==============================================================================
# Script: check_mesh_quality.py
# Purpose: ANSYS Mechanical mesh quality evaluation and quantitative health check.
# Metrics: Skewness and Orthogonal Quality.
# Output: PASS / WARN / FAIL status with actionable engineering remedies.
# Environment: ANSYS Mechanical ACT scripting console / PyMechanical.
#
# Scope note: This version checks Skewness / Orthogonal Quality for implicit
# structural and modal analyses and returns a dict. For LS-DYNA explicit CFL
# time-step tuning, per-body scanning, and CSV export, use
# ansys-mesh/scripts/check_mesh_quality.py (returns bool).
# ==============================================================================

def check_and_report_mesh_quality():
    """
    Evaluate model mesh quality metrics and print a structured report.

    :return: dict with statistics, status, and remediation actions.
    """
    print("==================================================================")
    print(">>> ANSYS Mechanical Mesh Quality Automated Check Started <<<")
    print("==================================================================")

    model = DataModel.Project.Model
    mesh = model.Mesh

    # 1. Verify mesh exists
    element_count = mesh.Elements
    node_count = mesh.Nodes

    if element_count == 0 or node_count == 0:
        print("[ERROR] Model has no mesh yet. Run Mesh.GenerateMesh() first.")
        return {"is_valid": False, "status": "NO_MESH"}

    print("Mesh size summary:")
    print("  - Elements: {:,}".format(element_count))
    print("  - Nodes:    {:,}".format(node_count))

    # 2. Extract mesh quality statistics
    stats = mesh.MeshStatistics

    max_skewness = stats.MaxSkewness if hasattr(stats, "MaxSkewness") else 0.0
    avg_skewness = stats.AverageSkewness if hasattr(stats, "AverageSkewness") else 0.0
    min_ortho = stats.MinOrthogonalQuality if hasattr(stats, "MinOrthogonalQuality") else 1.0
    avg_ortho = stats.AverageOrthogonalQuality if hasattr(stats, "AverageOrthogonalQuality") else 1.0

    print("\nMesh quality statistics:")
    print("  [Skewness]             Max: {:.4f} | Avg: {:.4f}".format(max_skewness, avg_skewness))
    print("  [Orthogonal Quality]   Min: {:.4f} | Avg: {:.4f}".format(min_ortho, avg_ortho))

    # 3. Grade element quality
    # Criterion A: Skewness
    if max_skewness < 0.50:
        skew_grade = "Excellent"
    elif max_skewness < 0.75:
        skew_grade = "Good"
    elif max_skewness < 0.85:
        skew_grade = "Acceptable"
    elif max_skewness < 0.95:
        skew_grade = "Warning: nonlinear oscillation risk"
    else:
        skew_grade = "Critical Fail: ill-conditioned stiffness"

    # Criterion B: Orthogonal Quality
    if min_ortho > 0.70:
        ortho_grade = "Excellent"
    elif min_ortho > 0.30:
        ortho_grade = "Good"
    elif min_ortho > 0.15:
        ortho_grade = "Acceptable"
    elif min_ortho > 0.05:
        ortho_grade = "Warning: reduced accuracy"
    else:
        ortho_grade = "Critical Fail: numerical singularity"

    print("\nElement quality grades:")
    print("  - Skewness grade:   {}".format(skew_grade))
    print("  - Orthogonal grade: {}".format(ortho_grade))

    # 4. Overall gate decision
    is_pass = True
    status = "PASS"
    remedy_actions = []

    if max_skewness >= 0.95 or min_ortho <= 0.05:
        is_pass = False
        status = "FAIL"
        remedy_actions.append("Severely distorted elements detected. Do not launch solver (divergence / pivot error risk).")
        remedy_actions.append("Action 1: Inspect CAD for sliver faces or tiny sharp edges.")
        remedy_actions.append("Action 2: Add local Face Sizing or Edge Sizing at distorted regions.")
        remedy_actions.append("Action 3: Switch mesh method from AllTriAllTet to HexDominant or MultiZone.")
    elif max_skewness >= 0.85 or min_ortho <= 0.15:
        status = "WARN"
        remedy_actions.append("Some elements are in the warning band; nonlinear contact or plasticity may converge slowly.")
        remedy_actions.append("Consider lowering local Growth Rate to 1.15 or below.")
    else:
        status = "PASS"
        remedy_actions.append("Overall mesh quality is acceptable for solving.")

    print("\n==================================================================")
    print(">>> Overall Quality Verdict: [{}] <<<".format(status))
    print("==================================================================")
    for idx, act in enumerate(remedy_actions, 1):
        print("  {}. {}".format(idx, act))
    print("==================================================================\n")

    return {
        "is_valid": is_pass,
        "status": status,
        "elements": element_count,
        "nodes": node_count,
        "max_skewness": max_skewness,
        "avg_skewness": avg_skewness,
        "min_orthogonal_quality": min_ortho,
        "avg_orthogonal_quality": avg_ortho,
        "remedies": remedy_actions
    }


if __name__ == "__main__":
    check_and_report_mesh_quality()
