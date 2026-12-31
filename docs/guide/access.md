---
title: Access and users
group: Setup
order: 41
---

# Access and users

Who can open ComfyShelf, from where, and with which account. By default only this computer can open the page,
and you are root, the owner.

## Signing in

You are root, the owner. On the first visit the page asks for a password. A password is optional while only this
machine can reach the page.

- Settings > Access sets, changes or removes root's password. Changing or removing a password asks for the current
  password first.
- With a password set, the page asks you to sign in. A session lasts 30 days.
- A new password signs that user out on every device.
- A password has at least 8 characters.
- After five wrong passwords in a row, signing in waits before the next try, and waits longer each time.
- If you forget root's password, run `./shelf password` on the machine. The command removes the password.

## Who gets in, and how they get there

Two separate settings decide whether a device can open ComfyShelf:

- **Reach** decides who may use this machine's own address: the machine itself, your home network, or anyone.
- **Tailscale** is a private route of its own, for your own devices only. While it is on, your Tailscale devices
  get in from anywhere, whatever Reach says.

**Reach** (Settings > Access, root):

| Reach | Who can open the page at this machine's address |
|---|---|
| This machine only | Browsers on the machine ComfyShelf runs on |
| The local network | Devices on your home network too. Requests from public addresses are refused |
| Everywhere | Any address. Root needs a password |

**The ways to reach the page:**

| Way | Address | Who can use it | Works with Reach |
|---|---|---|---|
| On this machine | `http://localhost:8865` | You, at the machine | Any |
| Your home network | `http://192.168.x.x:8865` (shown in Settings > Access) | Devices on your network | The local network or Everywhere |
| Tailscale | `https://comfyshelf.<your tailnet>.ts.net` | Only your own devices, signed in to your Tailscale account, from anywhere | Any, This machine only included |
| A tunnel such as ngrok, or a port forwarded on your router | A public address | Anyone who has the address | Everywhere only |

Only the HTTPS addresses allow installing the app and sending notifications: Tailscale's, or a tunnel's. See
"Install and notifications" below.

**Which to choose:**

- Only you, at the machine: This machine only, Tailscale off.
- You, from any device at home: The local network.
- You, from your own devices anywhere, with the app installed: Tailscale. Reach can stay as it is.
- Other people outside your home: Everywhere, a root password, and a tunnel. The guest (below) lets visitors in
  without a password, with limits.

**Tunnels.** ComfyShelf does not open your router. With [ngrok](https://ngrok.com) installed, running
`ngrok http 8865` on this machine gives the page a public HTTPS address. ComfyShelf shows it under From outside.
Anyone with that address can reach the page, so visitors through a tunnel count as coming from outside: they get
in only when Reach is Everywhere, and then only with a password or as the guest. A free ngrok address changes
each time ngrok starts.

**ComfyShelf's own services** (the engine, the builder and HADM) answer only on this machine, and only to
ComfyShelf. Each request must carry a key that `./shelf` creates at the first start and keeps in `.env`. Only the
owner of `.env` can read that file. Other users and programs on the machine cannot use the engine or the builder.

## Users and spaces

Spaces do not yet keep users fully apart. The known gaps are listed in the
[design notes](https://github.com/devvir/comfyshelf/blob/main/notes/spaces.md). Read them before you share ComfyShelf
with anyone.

A space is a folder in `output/`. Each user has a space of their own, and root can add shared spaces.

| Space | Folder | Who sees it |
|---|---|---|
| A user's own | `output/:name:/` | That user and root |
| Root's own | `output/:root:/` | Root |
| A shared space | `output/<name>/` | Root and the users it is given to |

Images, filters, counts and jobs belong to the space you are in. The engine, the models, the workflow templates and
the system settings belong to the machine.

**Users** (Settings > Users, root). Add a user by name. The user gets a one-time password, shown once, and sets a
password of their own at the first sign-in. From the same page root can reset a user's password or disable the
user.

The one-time password is hidden when its window opens. The eye button shows it and the copy button copies it.

**Moving to another space.** With more than one space, the menu of a picture or a video has **Move to space**, and
the selection's menu has it for all the selected files. It lists the other spaces you can put things in: your own
and the shared ones you were given. The file leaves the space you are in and appears in the other one, in the same
collection, with its tags and its artifacts.

Two kinds of file stay where they are, and a notice says so: a file the other space already has, and a file a job
that has not finished is being made from.

**Signing out.** **Log out** in the menu signs you out on this device. To sign in as someone else, type the other
name and password and press **Sign in**.

**What each user may do.** The table of users has one switch per user for each of these. Root always may.

| Switch | On | For a new user |
|---|---|---|
| Downloads | The user may download models | Off |
| Adult content | The user sees adult models and pictures in Explore, where **Adult content** is on for the machine | On |
| Cloud models | The user may choose a cloud language model, where the machine offers one | Off |

With **Adult content** off for a user, Explore shows that user nothing marked adult and no **NSFW** switch, and
language models are told to write nothing sexual. The switch covers what ComfyShelf shows and writes. It does not
judge what a model draws from a prompt the user types.

**Shared spaces.** Add a shared space and give it to any users. Those users all see the same images there.

**Switching.** A user with more than one space switches between them from the header. Root can switch to any
space. In another user's own space root can look at the images and delete them, and can change nothing else: no
stars, labels, names, uploads or new jobs. Root keeps deletion because root answers for what is stored on the
machine.

Each space remembers the tab you left it on, and opens there when you come back. A space you have not been in from this browser opens on the tab you are on, or on **Start** when that tab belongs to the space you left, as an open movie does.

**The guest** (Settings > Access, root) exists only while the reach is Everywhere. Anyone who opens the page can
continue as guest without a password. The guest has a space of its own and two limits, both settings: how many
jobs can wait at once, and how many jobs can be queued per day. Turning the guest off, or lowering the reach, ends
every guest session.
