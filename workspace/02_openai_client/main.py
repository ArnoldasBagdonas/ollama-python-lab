"""Ask Ollama a question through the OpenAI Chat Completions client."""

from openai import OpenAI

from lab_ollama import selected_profile


def main():
    profile = selected_profile()
    with OpenAI(base_url=profile.base_url, api_key="ollama") as client:
        response = client.chat.completions.create(
            model=profile.chat_model,
            messages=[
                {"role": "system", "content": "Answer as a visitor from another planet."},
                {"role": "user", "content": "Could an alien feel pain? Use one sentence."},
            ],
        )
    print(response.choices[0].message.content)


if __name__ == "__main__":
    main()
