
import torch
from transformers import (
    AutoProcessor,
    Qwen3_5ForConditionalGeneration,
)

MODEL_PATH = r"D:\Qwen3.5-4B"


def main():
    print("Loading Qwen processor...")

    processor = AutoProcessor.from_pretrained(
        MODEL_PATH,
        local_files_only=True,
    )

    print("Processor loaded.")
    print("Loading Qwen model on CPU...")

    model = Qwen3_5ForConditionalGeneration.from_pretrained(
        MODEL_PATH,
        torch_dtype=torch.float32,
        device_map="cpu",
        local_files_only=True,
    )

    model.eval()
    print("Model loaded successfully.")

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": "Reply with exactly: Qwen is working.",
                }
            ],
        }
    ]

    prompt = processor.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )

    inputs = processor(
        text=[prompt],
        return_tensors="pt",
    )

    print("Generating a short response...")

    with torch.inference_mode():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=30,
            do_sample=False,
        )

    generated_ids = output_ids[:, inputs["input_ids"].shape[1]:]

    response = processor.batch_decode(
        generated_ids,
        skip_special_tokens=True,
    )[0]

    print("\nQwen response:")
    print(response)


if __name__ == "__main__":
    main()
