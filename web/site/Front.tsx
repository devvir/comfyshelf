// The front page. What it says is the README's, shown: each part with a picture of the app doing it.
import type { ReactNode } from 'react';

const INSTALL = 'git clone https://github.com/devvir/comfyshelf && cd comfyshelf\n./shelf';

function Part({ title, picture, alt, narrow, children }: { title: string; picture: string; alt: string; narrow?: boolean; children: ReactNode }) {
  return <section className="part" data-narrow={narrow || undefined}><div><h2>{title}</h2>{children}</div>
    <img src={`images/${picture}.webp`} alt={alt} loading="lazy" width={narrow ? 780 : 2160} height={narrow ? 1328 : 1350} /></section>;
}

export function Front({ docs, repo }: { docs: (id: string) => string; repo: string }) {
  return <main id="main">
    <section className="hero">
      <h1>A friendlier way to run ComfyUI</h1>
      <p>ComfyUI is the most capable tool for making images and videos with open models, and the hardest to get started with.
        ComfyShelf installs it for your graphics card with one command, gives you a form instead of a graph, and keeps everything you make in a gallery you can search.</p>
      <div className="install"><pre><code>{INSTALL}</code></pre><button type="button" data-copy={INSTALL}>Copy</button></div>
      <p className="small">For Linux, macOS and Windows (in WSL). It needs Docker. NVIDIA, AMD and Intel Arc cards are found and set up for you. <a href={docs('guide/install')}>Installing and running</a></p>
      <img className="shot" src="images/gallery.webp" alt="ComfyShelf's gallery: a wall of images with their stars, collections and settings, and filters on the left" width="2160" height="1350" />
    </section>
    <Part title="Make images from a form" picture="new-task" alt="The New task window: a prompt, a model, a size and how many seeds">
      <p>Write a prompt, pick a model, say how many. ComfyShelf chooses a workflow that suits the model, and offers to download what is missing. Nothing is downloaded without your OK.</p>
      <p>Turn an image into a video, extend a video, or fix faces and hands in the same way. <a href={docs('guide/new-task')}>About New task</a></p>
    </Part>
    <Part title="Find anything you made" picture="image" alt="An image open in the side panel, with its prompt, model and sampling settings beside it">
      <p>Every image is listed by the settings it was made with: prompt, model, LoRA, seed, sampler. Filter by any of them, add collections, tags and stars, and open an image to see exactly how it was made.</p>
      <p><a href={docs('guide/gallery')}>About the gallery</a></p>
    </Part>
    <Part title="Compare models and seeds" picture="matrix" alt="The Matrix: a row for each model and a column for each seed of one prompt">
      <p>The Matrix lays out one prompt with a row for each model and a column for each seed, or any two settings you choose. Pick two images to see them side by side.</p>
    </Part>
    <Part title="Leave it running" picture="queue" alt="The queue: one job running and nine waiting, in a list">
      <p>Queue as much as you like. Jobs wait in order, survive a restart, and run on every card the machine has. Reorder, pause or cancel them at any time, and get a notification when they are done.</p>
      <p><a href={docs('guide/queue')}>About the queue</a></p>
    </Part>
    <Part title="The full canvas, when you want it" picture="canvas" alt="A workflow of eight nodes on the canvas">
      <p>Open any image's workflow as nodes, change it and run it. ComfyUI's own page is there too, and your custom nodes and workflows work as they are.</p>
      <p><a href={docs('guide/canvas')}>About the canvas</a></p>
    </Part>
    <Part title="Cut your videos together" picture="editor" alt="The video editor: a preview, and three clips on a timeline">
      <p>Join clips, trim them, change their speed and colour, add titles, and export the result to your gallery.</p>
      <p><a href={docs('guide/editor')}>About the video editor</a></p>
    </Part>
    <Part title="From your phone, too" picture="phone" alt="The gallery on a phone" narrow>
      <p>Install it from the browser on your phone or computer. It runs on your machine, and your images stay there.</p>
      <p><a href={docs('guide/phone')}>Phone and desktop app</a></p>
    </Part>
    <section className="end"><h2>Try it</h2><p>If you already use ComfyUI, your models, images and workflows are brought in without copying files on the same disk.</p>
      <p><a className="go" href={docs('guide/getting-started')}>Getting started</a><a href={repo}>See the code on GitHub</a></p></section>
  </main>;
}
