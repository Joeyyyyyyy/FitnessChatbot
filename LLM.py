from langchain_google_genai import ChatGoogleGenerativeAI
import os
import dotenv
import random
from langchain_groq import ChatGroq

import random

class RandomLLM:
    """
    Factory/proxy LLM that automatically chooses an API key,
    detects whether it's Groq or Gemini, and instantiates
    the appropriate class with correct defaults.
    """
    dotenv.load_dotenv()
    ALL_KEYS = [
        "GROQ_API_KEY","GROQ_BACKUP",
        "GOOGLE_API_KEY","GEM_PRO","GEMINI_API_2","GEMINI_API","GEMINI_TT"
    ]
    
    GROQ_KEYS = {"GROQ_API_KEY","GROQ_BACKUP"}
    GEMINI_KEYS = {"GOOGLE_API_KEY","GEM_PRO","GEMINI_API_2","GEMINI_API","GEMINI_TT"}

    def __init__(self, temperature: float = 0.8):
        # Pick a random key
        chosen_key = random.choice(self.ALL_KEYS)
        api_key = os.getenv(chosen_key)
        if not api_key:
            raise ValueError(f"API key {chosen_key} not found in environment.")

        # Detect which provider to use
        if chosen_key in self.GROQ_KEYS:
            m = "llama-3.1-8b-instant"
            self._engine = ChatGroq(model=m, temperature=temperature, api_key=api_key) #type:ignore
        elif chosen_key in self.GEMINI_KEYS:
            m = "gemini-2.5-flash"
            self._engine = ChatGoogleGenerativeAI(model=m, temperature=temperature, api_key=api_key) #type:ignore
        else:
            raise RuntimeError("Selected key does not belong to any known LLM provider.")

    # Delegate all attribute access to the underlying LLM
    def __getattr__(self, name: str):
        return getattr(self._engine, name)

    def __repr__(self):
        return f"<RandomLLM -> {self._engine.__class__.__name__}>"


class GroqLLM(ChatGroq):

    def __init__(self, temperature: float = 0.8, model: str = "llama-3.1-8b-instant"):
        # Load .env
        dotenv.load_dotenv()

        # Pick one of multiple configured keys
        api = os.getenv(self.get_random_key())

        # Call parent constructor
        super().__init__(
            model=model,
            temperature=temperature,
            api_key=api  # type: ignore
        )

    @staticmethod
    def get_random_key():
        """Supports multiple API keys for load-balancing or quotas."""
        keys = ["GROQ_API_KEY","GROQ_BACKUP"]
        return random.choice(keys)


class GeminiLLM(ChatGoogleGenerativeAI):

    def __init__(self , temperature:float = 0.8, model= "gemini-2.5-flash"):
        # Setting API Key
        dotenv.load_dotenv()
        api = os.getenv(GeminiLLM.get_random_key())
        # Initialize LLM
        super().__init__(model=model,temperature=temperature,
                                    api_key= api) #type:ignore

    @staticmethod
    def get_random_key():
        keys = ["GOOGLE_API_KEY", "GEM_PRO", "GEMINI_API_2", "GEMINI_API", "GEMINI_TT"]
        return random.choice(keys)

if __name__ == "__main__":
    llm=RandomLLM(temperature=0.2)
    print(llm.__repr__())
    print(llm.invoke(input("Enter your prompt: ")).content)