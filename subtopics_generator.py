from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from typing import List
from pydantic import BaseModel

class Section(BaseModel):
    name: str
    subtopics: List[str]

class Outline(BaseModel):
    sections: List[Section]

def subtopics_generator(query):
    llm = ChatGroq(model = "llama-3.3-70b-versatile")

    prompt = """You are the RESPONSIBLE TEACHER.
                Your Task:
                User gives you a topic name which he/she wants to learn.
                You should divide the topic into subtopics in the order, so that user will follow your
                instructed subtopics orderwise.
                You should Return the subtopics name in the Python Dictionary.
                KEY of the dictionary should be SUB TOPIC NAME.
                VALUE should be LIST of all sub topics or minitopics which comes under the sub topic.
                Make sure you cover all the sub topics. You should not miss any important topics or sub topics or mini topics.
                Do NOT sort the sections alphabetically.
                Donot give any extra statements. Output should be only list of sub topics.
                """

    result = llm.with_structured_output(Outline).invoke([SystemMessage(content=prompt)] + [HumanMessage(content=query)])
    outline_dict = {
    section.name: section.subtopics
    for section in result.sections
    }
    #print(outline_dict)
    return outline_dict

