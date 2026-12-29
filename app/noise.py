from diffprivlib.mechanisms import Laplace


def _laplace(value: float, epsilon: float, sensitivity: float) -> float:
    return float(Laplace(epsilon=epsilon, sensitivity=sensitivity).randomise(value))
