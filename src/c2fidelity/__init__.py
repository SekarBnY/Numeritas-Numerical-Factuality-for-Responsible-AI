"""C2 Scientific Fidelity research software."""
from .pipeline import Verifier, VerificationResult
from .providers import OpenAICompatible
__version__='0.1.0'
__all__=['Verifier','VerificationResult','OpenAICompatible']
