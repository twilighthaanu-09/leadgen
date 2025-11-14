from abc import ABC, abstractmethod
from typing import Dict, Any

class Agent(ABC):
    @abstractmethod
    def run(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Run the agent on the given event and return a dict result."""
        raise NotImplementedError
