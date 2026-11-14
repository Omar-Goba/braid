### Response object from OpenAI

```json
{
  "id": "resp_03c3a6859052b72c006ac7ebc2e4b087d280876b5309981e09",
  "created_at": 1791486914.0,
  "e rror": null,
  "incomplete_details": null,
  "instructions": null,
  "metadata": {},
  "model": "gpt-5.6 -luna",
  "object": "response",
  "output": [
    {
      "id": "msg_03c3a6859052b72c006ac7ebc4045487d2a32e8eb87b324fae",
      "content": [
        {
          "annotations": [],
          "text": "Hello! How can I help you today?",
          "type": "output_text",
          "logprobs": []
        }
      ],
      "role": "assistant",
      "status": "completed",
      "type": "message",
      "p hase": "final_answer"
    }
  ],
  "parallel_tool_calls": true,
  "temperature": 1.0,
  "tool_choice": "auto",
  "tools": [],
  "top_p": 0.98,
  "background": false,
  "completed_at": 1791486916.0,
  "conversation": null,
  "max_output_tokens": null,
  "max_tool_calls": null,
  "moderation": null,
  "previous_response_ id": null,
  "prompt": null,
  "prompt_cache_diagnostics": null,
  "prompt_cache_key": null,
  "prompt_c ache_options": null,
  "prompt_cache_retention": "24h",
  "reasoning": {
    "context": "all_turns",
    "eff ort": "medium",
    "generate_summary": null,
    "mode": "standard",
    "summary": null
  },
  "safety_identifi er": null,
  "service_tier": "default",
  "status": "completed",
  "text": { "format": { "type": "text" }, "verbosity": "medium" },
  "top_logprobs": 0,
  "truncation": "disabled",
  "usage": {
    "input_tokens": 70,
    "input_tokens_details": { "cache_write_tokens": 0, "cached_tokens": 0 },
    "output_tokens": 13,
    "output_tokens_details": { "reasoning_tokens": 0 },
    "total_tokens": 83
  },
  "user": null,
  "access_pr ograms": null,
  "billing": { "payer": "developer" },
  "frequency_penalty": 0.0,
  "presence_penalty": 0.0,
  "store": true,
  "tool_usage": {
    "image_gen": {
      "input_tokens": 0,
      "input_tokens_details": { "im age_tokens": 0, "text_tokens": 0 },
      "output_tokens": 0,
      "output_tokens_details": { "image_tokens": 0, "text_tokens": 0 },
      "total_tokens": 0
    },
    "web_search": { "num_requests": 0 }
  }
}
```
