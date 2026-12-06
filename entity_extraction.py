"""Extract named entities from the stories in a single topic of topics.json.

Modeled on https://github.com/dwillis/llm-archives/blob/main/entity_extraction.py,
adapted to read the topic-clustered structure in mountain_state/topics.json
(a list of topics, each with a `stories` list) rather than a flat list of posts.

Usage:
    GROQ_API_KEY=... python entity_extraction.py

Set TOPIC_ID below (or via the --topic-id flag) to pick the topic to process.
"""

import os
import json
import time
import argparse

from groq import Groq

# --- Configuration ---------------------------------------------------------

INPUT_FILE = "mountain_state/topics.json"
TOPIC_ID = 1
OUTPUT_FILE = "mountain_state/extracted_entities_topic_1.json"
MODEL = "qwen/qwen3.8-27b"


def load_topic_stories(file_path, topic_id):
    """Load topics.json and return the list of stories for the given topic_id."""
    with open(file_path) as f:
        topics = json.load(f)

    for topic in topics:
        if topic.get("topic_id") == topic_id:
            return topic.get("stories", [])

    raise ValueError(f"topic_id {topic_id} not found in {file_path}")


# --- Groq client -----------------------------------------------------------

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

prompt_template = """You are an entity extraction system. Extract named entities from the news story below and return ONLY a JSON object with these six keys, each mapping to a list of strings:

- "people": named individuals (e.g. "Jim Justice", "Joe Manchin").
- "places": named geographic locations (cities, counties, states, rivers, regions, named sites).
- "organizations": named companies, agencies, nonprofits, courts, committees, universities.
- "infrastructure": named roads, bridges, highways, transit lines, power lines, pipelines, plants, dams, mines and buildings.
- "laws_and_programs": named laws, bills, regulations, court cases, government programs and funds.
- "events": named storms, wars, elections, hearings, auctions, disasters and economic periods.

Rules:
1. Only include entities that are explicitly named in the text.
2. Return JSON only, with no surrounding text or explanation.
3. Use empty arrays for categories where nothing is found.
4. Deduplicate entities within each category.
5. Place each entity in only one category.
6. Use the full name exactly as written in the text.

Story text:
---
{content}
---
"""


def extract_entities(stories):
    all_entities = []
    total = len(stories)

    for i, story in enumerate(stories):
        print(f"Processing story {i + 1}/{total}...")

        if i > 0:
            time.sleep(2)

        content = story.get("content", "")
        link = story.get("link", "")

        prompt = prompt_template.format(content=content)

        try:
            completion = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_completion_tokens=4096,
                top_p=1,
                stream=False,
                response_format={"type": "json_object"},
                stop=None,
            )

            response_text = completion.choices[0].message.content
            entities = json.loads(response_text)
            entities["url"] = link
            entities["title"] = story.get("title", "")
            all_entities.append(entities)
            print(json.dumps(entities, indent=2))
        except json.JSONDecodeError as e:
            print(f"JSON decode error for story {i + 1}: {e}")
            print(f"Raw response: {response_text}")
        except Exception as e:
            print(f"Error processing story {i + 1}: {e}")

    return all_entities


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default=INPUT_FILE, help="Path to topics.json")
    parser.add_argument("--topic-id", type=int, default=TOPIC_ID, help="topic_id to process")
    parser.add_argument("--output", default=OUTPUT_FILE, help="Path to write entities JSON")
    args = parser.parse_args()

    stories = load_topic_stories(args.input, args.topic_id)
    print(f"Loaded {len(stories)} stories for topic_id {args.topic_id}")

    all_entities = extract_entities(stories)

    with open(args.output, "w") as f:
        json.dump(all_entities, f, indent=2)

    print(f"Done. Wrote {len(all_entities)} records to {args.output}")


if __name__ == "__main__":
    main()
