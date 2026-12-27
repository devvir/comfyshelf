---
title: Extensions
group: Settings and access
order: 45
---

# Extensions

An extension adds something to ComfyShelf: a tool in the side panel, a new kind of attribute, a set of templates. Some
come with ComfyShelf. Others can be installed.

**Settings** > **Extensions** lists them all. Only root can change them.

- **On** switches an extension on or off for everyone. What it adds goes and comes back at once. Nothing it saved is lost.
- **Install from a file...** takes the extension's `.zip`. **Install from the link** takes an `https` address of one.
  Installing a newer version replaces the old one.
- **Remove** deletes an installed extension. What it saved is kept, and is there again if the extension is installed again.
  An extension that comes with ComfyShelf can only be switched off.

An extension runs its own code in ComfyShelf, on the server and in the page, and it can read every user's files. Install
only extensions from people you trust.

Some extensions run a program of their own beside ComfyShelf. Its setup starts when the extension is installed and can take a
few minutes. The list says when it is under way, and offers **Try again** if it could not be completed.

Some extensions build on others. The list says so under the extension's name:

- **Needs** names the extensions it cannot work without. Switching one of those off stops it too, and ComfyShelf asks
  first. It works again as soon as the other is switched on.
- **Does more with** names extensions that add to what it can do. It works without them.

When an extension cannot run, its line in the list says why, and everything else goes on working.

ComfyUI's node packs are not extensions. They are installed in Library > [Node packs](models.md) and work as they do in
ComfyUI. To write an extension, see [Writing an extension](../dev/extensions.md).
