from typing import TypedDict, Annotated, List, Optional
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sys
import os
import uuid
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

from langchain_core.messages import HumanMessage, BaseMessage
from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import MemorySaver

# Add parent directory for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import LLM
from LLM import GeminiLLM

# Import tools
from fitness_tools import FITNESS_TOOLS

# Import prompt
from fitness_prompt import FITNESS_PROMPT

# ---------------------------
# FastAPI App
# ---------------------------
app = FastAPI(title="Fitness Assistant")

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

@app.get("/")
def home(request: Request):
    print("[INFO] Serving index.html")
    return templates.TemplateResponse("index.html", {"request": request})

# ---------------------------
# API model 
# ---------------------------
class MessageRequest(BaseModel):
    message: str
    session_id: Optional[str] = None  

# ---------------------------
# LangGraph Agent
# ---------------------------

def extract_text_safely(response):
    """
    Normalizes any LLM return format:
    - raw string
    - list of dicts: [{"type":"text", "text":"..."}]
    - BaseMessage objects with .content
    """

    # If it's already a string → return as is
    if isinstance(response, str):
        return response

    # If it's a list → try extracting from each part
    if isinstance(response, list):
        for part in response:
            if isinstance(part, dict) and "text" in part:
                return part["text"]
            if isinstance(part, dict) and "content" in part:
                return part["content"]

        # Fallback
        return str(response)

    # If it's a LangChain message object
    if hasattr(response, "content"):
        return response.content

    # Last fallback
    return str(response)


class LoggingToolNode(ToolNode):
    def __init__(self, tools):
        super().__init__(tools)
        
    def __call__(self, state):
        print("🔧 LoggingToolNode called")
        logging.info("🔧 LoggingToolNode called")
        
        messages = state.get("messages", [])
        print(f"🔧 Messages in state: {len(messages)}")
        
        if messages:
            last_message = messages[-1]
            print(f"🔧 Last message type: {type(last_message)}")
            print(f"🔧 Last message has tool_calls: {hasattr(last_message, 'tool_calls')}")
            
            if hasattr(last_message, "tool_calls") and last_message.tool_calls:
                print(f"🔧 Tool calls found: {len(last_message.tool_calls)}")
                for tool_call in last_message.tool_calls:
                    tool_name = tool_call.get("name", "unknown")
                    tool_args = tool_call.get("args", {})
                    print(f"🔧 EXECUTING TOOL: {tool_name} with args: {tool_args}")
                    logging.info(f"🔧 EXECUTING TOOL: {tool_name} with args: {tool_args}")
            else:
                print("🔧 No tool calls found in last message")
        
        result = super().__call__(state)
        
        # Log the result
        if result and "messages" in result:
            print(f"🔧 Tool execution returned {len(result['messages'])} messages")
            for msg in result["messages"]:
                if hasattr(msg, "content"):
                    print(f"🔧 TOOL RESULT: {msg.content}")
                    logging.info(f"🔧 TOOL RESULT: {msg.content}")
        
        return result

class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]

class FitnessAgent:
    def __init__(self):
        print("[INFO] Initializing FitnessAgent")
        self.llm = GeminiLLM(temperature=0.7)
        self.fitness_llm = self.llm.bind_tools(FITNESS_TOOLS)
        self.graph = self._create_graph()
        print("[INFO] FitnessAgent initialized successfully")

    def _create_graph(self):
        memory = MemorySaver()
        print("[INFO] Creating workflow graph")
        workflow = StateGraph(AgentState)
        workflow.add_node("agent", self._agent_node)
        workflow.add_node("fitness_tools", LoggingToolNode(FITNESS_TOOLS))
        workflow.add_edge(START, "agent")
        workflow.add_conditional_edges(
            "agent", self._should_continue,
            {"fitness_tools": "fitness_tools", "end": END}
        )
        workflow.add_edge("fitness_tools", "agent")
        compiled = workflow.compile(checkpointer=memory)
        print("[INFO] Workflow graph created and compiled")
        return compiled

    def _agent_node(self, state: AgentState):
        print(f"[DEBUG] _agent_node called for fitness domain")

        messages = state["messages"]
        print("[DEBUG] Incoming conversation history:")
        for idx, msg in enumerate(messages):
            t = msg.__class__.__name__
            print(f"  {idx}. ({t}) {msg.content}")

        # System prompt injection
        if not messages or not any(FITNESS_PROMPT in msg.content for msg in messages):
            input_messages = [HumanMessage(content=FITNESS_PROMPT)] + messages
        else:
            input_messages = messages

        print("[DEBUG] Sending the following messages to LLM:")
        for idx, msg in enumerate(input_messages):
            print(f"  {idx}. [{msg.__class__.__name__}] {msg.content[:80]}{'...' if len(msg.content)>80 else ''}")

        response = self.fitness_llm.invoke(input_messages)
        has_tools = hasattr(response, "tool_calls") and bool(response.tool_calls)
        print(f"[DEBUG] LLM responded (tool_calls={has_tools})")

        return {"messages": [response]}

    def _should_continue(self, state: AgentState):
        last_message = state["messages"][-1]
        print(f"[DEBUG] _should_continue checking last message for tool_calls")
        print(f"[DEBUG] Last message type: {type(last_message)}")
        print(f"[DEBUG] Last message content: {getattr(last_message, 'content', 'No content')[:100]}")
        logging.info(f"[DEBUG] _should_continue checking last message for tool_calls")

        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            print(f"[DEBUG] Tool call detected, routing to fitness_tools")
            print(f"[DEBUG] Tool calls: {last_message.tool_calls}")
            logging.info(f"🔧 TOOL CALLS DETECTED: {[call.get('name', 'unknown') for call in last_message.tool_calls]}")
            return "fitness_tools"
        print("[DEBUG] No tool call detected, ending")
        logging.info("[DEBUG] No tool call detected, ending")
        return "end"

    def process_message(self, message: str, session_id: str = None):
        if not session_id:
            session_id = str(uuid.uuid4())
            print(f"[INFO] No session_id provided. Generated new session_id: {session_id}")
        else:
            print(f"[INFO] Using provided session_id: {session_id}")

        print(f"[INFO] Processing message for fitness domain")

        initial_state = {"messages": [HumanMessage(content=message)]}
        result = self.graph.invoke(initial_state, config={"configurable": {"thread_id": session_id}, "recursion_limit": 10})
        response_text = result["messages"][-1].content
        print(f"[INFO] Processed message. Response: {response_text}")
        return response_text, session_id
    

# ---------------------------
# Initialize agent
# ---------------------------
print("[INFO] Initializing global agent instance")
agent_instance = FitnessAgent()
print("[INFO] Global agent instance ready")

# ---------------------------
# API endpoint
# ---------------------------
@app.post("/get_greeting")
def get_greeting():
    """Get initial greeting message for fitness domain"""
    try:
        session_id = str(uuid.uuid4())
        greeting = "Hello! Welcome to our Fitness Services. I'm your dedicated fitness assistant, ready to help you with your fitness journey. How can I assist you today?"
        return JSONResponse({"response": greeting, "session_id": session_id})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

class TTSRequest(BaseModel):
    text: str
    voice: str = "alloy"  # Options: alloy, echo, fable, onyx, nova, shimmer

@app.post("/chat")
def process_message_endpoint(request: MessageRequest):
    try:
        print(f"[INFO] /chat endpoint called with payload: {request.dict()}")
        response_text, session_id = agent_instance.process_message(
            request.message,
            request.session_id
        )
        response_text = extract_text_safely(response_text)
        print(f"[INFO] /chat response: {response_text}")
        return JSONResponse({"response": response_text, "session_id": session_id})
    except Exception as e:
        print(f"[ERROR] Exception in /chat: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)

# Force logging configuration for uvicorn
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
else:
    # Ensure logging works when run with uvicorn command
    import sys
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout)
        ],
        force=True
    )
