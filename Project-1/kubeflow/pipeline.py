def build_pipeline() -> dict[str, str]:
    """
    Stub describing the Kubeflow pipeline contract.
    Replace with a real kfp.dsl pipeline in a target cluster.
    """

    return {
        "name": "fraud-retraining",
        "steps": "extract_features -> train_model -> evaluate -> register",
    }
