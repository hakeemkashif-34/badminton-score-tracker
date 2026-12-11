"""Where to run the model: Apple's GPU (mps) on a Mac with one, else CPU."""


def pick_device(mps_available, requested=None):
    """"mps" or "cpu". Asking for mps on a machine without it gives cpu."""
    if requested == "cpu":
        return "cpu"
    return "mps" if mps_available else "cpu"


def best_device(requested=None):
    import torch

    return pick_device(torch.backends.mps.is_available(), requested)
