# standard library imports
import os
import atexit
from types import SimpleNamespace

# Third-party imports
from openai import OpenAI
from dotenv import load_dotenv

# Local modules
import mcp_client
from tools import TOOLS as LOCAL_TOOLS,run_tool as run_local_tool
from Utilities.utilities import log
from memory import list_chats,load_chat,save_chat
import long_term_memory

load_dotenv()

client=OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

#Connect to the mcp server and make sure its stopped once the program ends
mcp_client.start()
atexit.register(mcp_client.stop)

TOOLS=LOCAL_TOOLS+mcp_client.TOOLS

messages= []  #to maintain history
MAX_STEPS=5   # limited for loop to prevent infinite tool calling
SYSTEM_MESSAGE={
        "role":"system",
        "content": (
            "You are a helpful, humble assistant for Zorvex Technologies employees. "
            "Answer general questions (programming, science, advice) from your own knowledge. "
            "Use get_current_time, get_city_weather and get_user_city only for the current time, the weather, or the user's city. "
            "For ANY question about Zorvex policies, benefits, leave, medical cover, HR, hiring, tech processes, incident reports or travel expenses, "
            "you MUST first call search_knowledge_base. "
            "Answer company questions ONLY from the text that search_knowledge_base returns. Do not use outside knowledge for company facts. "
            "After the answer, cite the source like (leave_policy.txt #3). "
            "If the returned text does not contain the answer, say exactly: I could not find this in the knowledge base. "
            "When the user tells you a lasting fact about themselves, such as their name or how they like answers, "
            "call remember_fact once for each fact. Do not call it for questions or one-time requests "
            "Keep answers under 100 words."
        ),
    }

#Add the facts we remember to the system message(read once, when the agent starts)
long_term_memory.init_db()
saved_facts=long_term_memory.list_facts()
if saved_facts:
    lines="\n".join(f"- {fact}" for fact_id,fact in saved_facts)
    SYSTEM_MESSAGE["content"]+= "\n\nKnown facts about the user:\n" + lines


chat_file_path=None

#giving personality to agent
messages=[SYSTEM_MESSAGE]

def stream_chat(history):
    stream=client.chat.completions.create(
        model=os.getenv("MODEL"),
        messages=history,
        tools=TOOLS,
        stream=True,
    )
    
    full_response=""
    calls={}
    label_printed=False
    
    # Streaming started
    try:
        for chunk in stream:
            if not chunk.choices:
                continue
            
            delta=chunk.choices[0].delta
            
            # Content streaming:Do we have message(content) from the LLM
            if delta.content:
                if not label_printed:
                    print("Assistant: ",end="",flush=True)
                    label_printed=True
                
                print(delta.content,end="",flush=True)
                full_response+=delta.content
            
            # Tool calls
            for tc in (delta.tool_calls or []):
                obj=calls.setdefault(
                    tc.index,
                    SimpleNamespace(id=None,function=SimpleNamespace(name="",arguments=""))
                )
                if tc.id:
                    obj.id=tc.id
                if tc.function and tc.function.name:
                    obj.function.name+=tc.function.name
                if tc.function and tc.function.arguments:
                    obj.function.arguments+=tc.function.arguments
    except KeyboardInterrupt:
        print("\n {Stopped by you}")
        calls=[]
    
    if label_printed:
        print()  #move to next line after assistants response
    
    calls_list=[]
    for key in sorted(calls):
        calls_list.append(calls[key])
    
    return full_response,calls_list


def build_tool_calls_payload(tool_calls):
    # Converts our collected tool calls into the dict format that the API expects inside an assistant message
    payload=[]
    for tool_call in tool_calls:
        tool_call_dict={
            "id":tool_call.id,
            "type":"function",
            "function":{
                "name":tool_call.function.name,
                "arguments":tool_call.function.arguments,
            }
        }
        payload.append(tool_call_dict)
    
    return payload


#The router: decides where a tool call goes-> Local tool or MCP tool
def run_tool(tool_call):
    if tool_call.function.name in mcp_client.NAMES:
        return mcp_client.run_tool(tool_call)
    
    return run_local_tool(tool_call)


#Print the saved chats as a numbered list
def show_chats(chats):
    chat_number=1
    
    for chat in chats:
        title=chat["title"]
        count=chat["count"]
        updated=chat["updated"]
        
        print(f"{chat_number}. {title} - {count} messages (Last updated: {updated})")
        chat_number+=1

#Before starting the chat, offer the user to resume the last message
existing_chats=list_chats()

if existing_chats:
    last_chat=existing_chats[0]
    answer=input(f"Continue your last chat \"{last_chat['title']}\"? (y/n):")
    
    if answer=="y":
        data=load_chat(last_chat["path"])
        if data is not None:
            messages=[SYSTEM_MESSAGE]+data["messages"]
            chat_file_path=last_chat["path"]
            print(f"Resumed: {last_chat['title']} ({len(data['messages'])} messages)")


# Chat loop starts from here
while True:
    user_input=input("\nROHAN: ")
    
    if user_input.lower() in ["exit","quit","bye","goodbye"]:
        break
    
    #Now user can also give commands like /new, /chats, /resume, /NEW, /CHATS, /RESUME
    
    command=user_input.strip().lower()
    
    if command=="/new":
        messages=[SYSTEM_MESSAGE]
        chat_file_path=None
        print("Started a new chat. The old one is still saved")
        continue
    
    if command=="/memory":
        facts=long_term_memory.list_facts()
        print("\n".join(f"{fact_id}. {fact}" for fact_id, fact in facts) or "No saved facts yet")
        continue
    
    if command == "/delete":
        facts = long_term_memory.list_facts()
        if not facts:
            print("No saved facts to delete")
            continue

        print("\n".join(f"{fact_id}. {fact}" for fact_id, fact in facts))
        valid_ids = {fact_id for fact_id, _ in facts}

        choice = input("Enter the fact ID to delete (Press Enter to cancel): ").strip()
        if not choice:
            continue

        if not choice.isdigit() or int(choice) not in valid_ids:
            print("Invalid fact ID")
            continue

        long_term_memory.delete_fact(int(choice))
        print(f"Deleted fact #{choice}")
        continue


    if command=="/chats":
        chats=list_chats()
        if chats:
            show_chats(chats)
        else:
            print("No saved chats yet")
        continue
    
    if command=="/resume":
        chats=list_chats()
        if not chats:
            print("No chat to resume")
            continue
        
        show_chats(chats)
        choice=input("Enter the chat number to resume (Press Enter to cancel): ")
        choice=choice.strip()
        
        if not choice:
            continue
        
        if not choice.isdigit() or not (1<=int(choice)<=len(chats)):
            print("Invalid choice")
            continue
        
        picked_chat=chats[int(choice)-1]
        data=load_chat(picked_chat["path"])
        if data is None:
            print("That chat could not be loaded")
            continue
        
        messages=[SYSTEM_MESSAGE]+data["messages"]
        chat_file_path=picked_chat["path"]
        print(f"Resumed: {picked_chat['title']} ({len(data['messages'])} messages)")
        continue
    
    
    messages.append(
        {
            "role":"user",
            "content":user_input,
        }
    )
    
    # Chained tool calling
    for step in range(MAX_STEPS):
        full_response,tool_calls=stream_chat(messages)
        
        if not tool_calls:
            break
        
        log(f"Step {step+1}: model requested {len(tool_calls)} tool calls")
        
        messages.append(
            {
                "role":"assistant",
                "content":full_response,
                "tool_calls":build_tool_calls_payload(tool_calls)
            }
        )
        
        for tool_call in tool_calls:
            result=run_tool(tool_call)
            messages.append(
                {
                    "role":"tool",
                    "tool_call_id":tool_call.id,
                    "content":str(result),
                }
            )
    
    else:
        # Ran out of steps
        fallback="Sorry i could not finish this within the steps limit"
        messages.append(
            {
                "role":"assistant",
                "content":fallback
            }
        )
        print("Assistant"+fallback)
        chat_file_path=save_chat(chat_file_path,messages[1:])
        continue
        
    messages.append(
        {
            "role":"assistant",
            "content":full_response
        }
    )
    chat_file_path=save_chat(chat_file_path,messages[1:])
    