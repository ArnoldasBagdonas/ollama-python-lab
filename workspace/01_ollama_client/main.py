"""List local Ollama models and generate a one-sentence answer."""

from ollama import Client

from lab_ollama import selected_profile


def main():
    profile = selected_profile()
    client = Client(host=profile.base_url.rstrip("/").removesuffix("/v1"))
    print("Installed models:", ", ".join(model.model for model in client.list().models))
    response = client.generate(
        model=profile.native_model,
        prompt="Could an alien feel pain? Answer in one sentence.",
    )
    print(response.response)


if __name__ == "__main__":
    main()
