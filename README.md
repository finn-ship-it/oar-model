# Oar models

Run Oar on your own computer. **Pocket** is the small model used by Oar’s browser assistant. **Desktop** is an optional larger model for drafting. Both work offline after a one-time download. Hugging Face trained the models. RamWeave packages the verified weights with a local runner.

| Profile | Model | Download | Run it in |
| --- | --- | ---: | --- |
| Pocket | SmolLM2-360M-Instruct, Q8_0 | 386 MB | Oar’s browser assistant or a terminal |
| Desktop | SmolLM3-3B, Q4_K_M | 1.92 GB | A terminal |

## Run Pocket

You need Python 3.9 or later. Download and extract the source ZIP from the release, or clone this repository. Open a terminal in the folder containing `oar.py`. On Windows, use `py -3` in place of `python3`. [Download the release](https://github.com/finn-ship-it/oar-model/releases/tag/v1.0.0)

```sh
python3 oar.py setup
python3 oar.py ask "Write a three-word title for a notebook about gardening."
```

On the release test Mac, Pocket replied “Garden, Water, Sunlight”. For a question you want to keep out of your shell history, run `python3 oar.py ask` on its own and type at the prompt.

Setup downloads the official llama.cpp CPU runtime and the selected model into `.oar` in this folder. It checks SHA-256 before installing either. Rerun setup to resume an interrupted download. The verified model is also a normal GGUF file you can copy to another device.

## Run Desktop

```sh
python3 oar.py setup --model desktop
python3 oar.py ask --model desktop "Rewrite this as a short notice. The repair café meets at West Hall this Wednesday at 16:30. Please bring your broken item."
```

The supplied profiles use a 1,024-token context and generate up to 108 tokens per answer on two CPU threads. Desktop uses SmolLM3’s non-thinking mode. Keep source passages short and check dates, facts, arithmetic and translations against your original material. In a local test both models invented a shop closing time that the prompt had left unspecified.

## Use the weights elsewhere

Download a GGUF directly from the release, or use `python3 oar.py fetch --model pocket` to download and verify the file without installing the runtime. Choose **Private AI → Import model file** in Oar’s browser assistant to open the Pocket GGUF. For Desktop choose `--model desktop` and a native GGUF runtime.

| File | Exact bytes | SHA-256 | Original publisher copy |
| --- | ---: | --- | --- |
| [smollm2-360m-instruct-q8_0.gguf](https://github.com/finn-ship-it/oar-model/releases/download/v1.0.0/smollm2-360m-instruct-q8_0.gguf) | 386,404,992 | `48ab3034d0dd401fbc721eb1df3217902fee7dab9078992d66431f09b7750201` | [HuggingFaceTB](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/blob/593b5a2e04c8f3e4ee880263f93e0bd2901ad47f/smollm2-360m-instruct-q8_0.gguf) |
| [SmolLM3-Q4_K_M.gguf](https://github.com/finn-ship-it/oar-model/releases/download/v1.0.0/SmolLM3-Q4_K_M.gguf) | 1,915,305,312 | `8334b850b7bd46238c16b0c550df2138f0889bf433809008cc17a8b05761863e` | [ggml-org](https://huggingface.co/ggml-org/SmolLM3-3B-GGUF/blob/4965cb60b150737b68a0408c36aeefb65078f894/SmolLM3-Q4_K_M.gguf) |

The runner tries the GitHub release first and uses the pinned publisher file if the mirror is unavailable. `ask` reads the model from disk, runs inference on this computer and prints the answer to the terminal. You can set `OAR_HOME` to a different download directory before setup. Keep the runner and `.oar` directory together to use them offline on a compatible computer.

## Runtime and licences

The release pins llama.cpp b12503 CPU archives for Apple silicon and Intel Macs, Ubuntu x86-64 and ARM64, and Windows x64 and ARM64. Both profiles were run on an Apple silicon Mac. The other archive identities and contents were checked. To use a separately installed copy of this build, download the weights with `fetch` and pass `--runtime /path/to/llama-completion` to `ask`. [Upstream llama.cpp build](https://github.com/ggml-org/llama.cpp/releases/tag/b12503) · [Pinned files and runtime digests](models.json)

Hugging Face’s Smol Models Research team trained both models and published the Pocket GGUF. The Desktop GGUF conversion comes from ggml-org. Both files are distributed unchanged under Apache 2.0. RamWeave’s runner and profiles use the MIT licence. The runtime is released by llama.cpp under its own MIT licence. [SmolLM2 model card](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) · [SmolLM3 model card](https://huggingface.co/HuggingFaceTB/SmolLM3-3B) · [Attribution](NOTICE.txt) · [Weight licence](Apache-2.0.txt) · [Runner licence](LICENSE) · [Runtime licence](llama.cpp-MIT.txt)
