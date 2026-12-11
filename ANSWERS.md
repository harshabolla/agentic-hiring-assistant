Q1 — How would you prevent an infinite agent loop?

In my graph, the model can ask for a tool, get the result, and then decide what to do next. The loop becomes a problem if the model keeps asking for the same information. For example, it might request the salary benchmark for Data Scientist in New York City again, even though that result is already in the conversation. Each extra turn adds latency and uses another model call.

For this assignment, I set recursion_limit=8 when the API invokes the graph. If the graph exceeds that limit, the API catches GraphRecursionError and returns a 502 with a clear message. I would keep that limit in production and add a separate tool-call budget, because one graph step can run more than one tool.

I would also record the tool name and arguments after each successful call. If the model asks for the same salary lookup again, the workflow can reuse the result. To test that safeguard, I’d script a model that repeatedly asks for the same lookup and check that the graph exits without saving a completed evaluation.


Q2 — How would you support persistent follow-up conversations?

Right now, the API returns an evaluation ID and saves the candidate’s metadata in memory. That works for the assignment. If a recruiter comes back and asks, “What would the salary benchmark be for a senior role?”, I would also need the original job title, location, and previous tool result to understand the follow-up.

I would give each evaluation a LangGraph thread_id and link it to the evaluation ID returned by the API. The graph would use a durable checkpointer so the conversation can continue after a service restart. A follow-up endpoint would check that the requester has access to the evaluation, then add the new message to the same thread.

For the senior-role example, I’d keep the original evaluation available and create a follow-up scenario with the updated title. I’d run the salary lookup again with that title and keep the earlier skill score if the required skills are identical. That gives the recruiter a clear record of what changed and which result came from each request.


Q5 — How would you add human approval before tool execution?

I would add an approval node between the agent and ToolNode. When the model proposes a tool call, I’d show the reviewer the tool name, the arguments, and why the call is needed. For example, they could see that the agent wants to look up the salary benchmark for Data Scientist in New York City. The node would call interrupt() to pause the graph, and the API would return a pending approval response.

When the reviewer makes a decision, the API would verify their access and resume the same thread using Command(resume=...). Approval would release the exact call the reviewer saw. Rejection would end the run with a review status and withhold the recommendation. Any later tool calls would go through the same approval step.

One detail I’d pay attention to is that LangGraph runs the interrupted node again from the beginning when it resumes. I’d keep the code before interrupt() free of side effects and record the decision against the tool-call ID once. I’d test approval, rejection, and a double-click on Approve to confirm the tool runs only once.