---
title: Instructions
group: Engine
order: 45
---

# Instructions

ComfyShelf uses language models for you: the prompt helper turns your words into a prompt, and Movies writes a script from a
story. Each of them is given instructions. **Tools** > **Instructions** shows every one, and lets you change it.

You never have to. ComfyShelf's own instructions are used until you write others.

## Change one

Choose a text on the left and write. It is saved as you type, and used from the next time something is asked.

- A dot marks the texts you changed. **ComfyShelf's own** shows the original below yours.
- **Reset** puts the original back.
- A text you did not change follows ComfyShelf's, so an update can improve it. One you changed stays as you wrote it.
- Changes are for the space you are in. Other users keep theirs.

## Words in braces

A word in braces, such as `{cast}`, is where ComfyShelf puts something: here, who is in the movie. The list under the text
says what each one stands for. You can move them, or take them out.

A line is left out when nothing it asks for is there. `Pace: {pace}` is not sent when no pace is chosen.

Some instructions end with the form the answer must have. ComfyShelf reads the answer in that form, so keep its lines.

## Add your own

**Add** beside a list makes a new one: a prompt style, a type of movie, a look. **Copy** starts from one that is there.

A prompt style says which families of models it is for. An asterisk stands for every family no other style names.

## Always added

A few words are added whatever the instructions say. They are shown under the text, with what changes them.

## What was asked

After the prompt helper has written, **What was asked** shows the instructions and your words as they were sent. A movie
keeps everything asked for it, with the answers.

## How a language model writes

**Settings** > **ComfyUI** > **Language models** has the address of a language model server, and how models write: the
temperature, how long answers may get, whether they think first.

## Who writes

Three kinds of language model can write a prompt or a movie. Root decides which exist. Each person then chooses one
where something is written, and the choice is kept on that device.

| Model | Where it runs | What to weigh |
|---|---|---|
| ComfyShelf's own | On a card of this machine | Nothing leaves the machine. It waits until a card is free |
| A language model server | On this machine or your network, such as Ollama | Nothing leaves your network. It does not wait for a card |
| A cloud model | At a service on the internet | It answers at once. Your prompt or your story is sent to that service |

A cloud model says so in its name wherever it is offered: *cloud: your text leaves ComfyShelf*. It is never chosen
for you. Only the instructions and your text are sent. Your user name, your files and this machine's address are not.

### Offering cloud models

Root turns on **Cloud language models** under **Settings** > **ComfyUI** > **Language models**, and gives:

| Setting | What to enter |
|---|---|
| Cloud address | The address the service gives for OpenAI's API. Most end in `/v1` |
| Cloud key | The key the service gave you. Other users never see it |
| Cloud models | The names of the models to offer, separated by commas |

Any service that answers as OpenAI's API does can be used. What the service keeps of the texts sent to it is in that
service's own terms. Read them before you offer its models to other people.
