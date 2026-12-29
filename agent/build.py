from .agent import Agent
from .config import Config
from .llm import ChatModel
from .memory import Memory
from .tools import Toolbox


def build(config=None):
    config = config or Config()
    memory = Memory(config.db)
    return Agent(ChatModel(config), Toolbox(memory, config.docs), memory, config)
