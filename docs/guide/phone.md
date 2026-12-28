---
title: Phone and desktop app
group: Setup
order: 40
---

# Phone and desktop app

ComfyShelf works on a phone as well as on a computer. You can install it as an app, and it can notify you when the
queue is done, a job fails or a download finishes.

## On a phone

The page lays itself out for a narrow screen, and the tabs sit along the bottom.

![The gallery on a phone](../images/phone.webp)

| On a computer | On a phone |
|---|---|
| The gallery filters | **Filters** opens them as a sheet |
| Ctrl+click to select, in the gallery and the queue | **Select**, then tap |
| Right click | Long press, anywhere a right click shows a menu. An entry marked **›** opens in the same place, with the way back on top |
| Hold Shift, Ctrl or Alt to delete for good | **Delete** is always in the menu, under **Move to trash** |
| Shift+click on Queue, to queue at the top | The arrow button beside **Queue** |
| Hold the pointer on a stack | Long press unfolds the stack, a tap pins it |
| Grid or Matrix, Group by, Stack by | **Arrange** shows them. The button counts the ones set |
| The card size slider | **−** and **+** set how many images go across |

Images show two across unless changed. The side panel and every window fill the screen.

The line above the tabs says what the queue is doing. A tap on it opens the status page, with the processors, the memory
and the disk, and **Preview** at its end opens the live preview. While something is selected, the actions for the selection take the place of that line and the
tabs. The bar holds the few used most. **More...** opens the menu with everything else that can be done with the
selection. **Clear selection** brings the line and the tabs back.

Held sideways, the side panel shows the picture beside its details, and the gallery's toolbar scrolls with the images.

In the side panel:

- Swipe left or right across the picture for the next or previous image.
- Swipe up or down for the image below or above. In the Matrix, that is the next row of the same column.
- Drag the bar under the picture to give the picture or its details more room.
- Double tap the picture to show it alone on the whole screen, without buttons or details. Pinching in at its
  natural size does the same. Swiping still moves between images, and a tap brings the details back.
- In full screen, a tap hides the buttons, and another tap brings them back.
- A list to choose from opens without the keyboard. Only a list of more than 300 entries takes typing, to narrow it.

Zoomed in, a finger moves the picture. Keep going past its edge and the next image comes in, at its whole size. The
**More actions** button beside Close holds everything a right click on the picture offers.

In the queue, tap a job for the bar that moves it, cancels it or starts a new task from it. In Tools, lists show
each entry as a block, so nothing is cut off at the side.

The canvas needs a large screen. Its tab says so and offers to open it anyway.

**Full screen** (the button beside Select, or a pinch out in the gallery) shows the images alone, one per screen.
Swipe up and down to move through them. A pinch in, or the × that a tap shows in the corner, goes back to the
gallery at the image you were on.

On a touch screen there is no Ctrl to add a filter value, so a tap adds it, and a tap on a picked value removes it.
In the Matrix, each row's name sits on a line above the row, so the images keep the screen's width.

The jobs that are running are one line each, filled as far as they are done. Tap a line for the job's settings and
**Cancel**. For the waiting jobs, the queue shows each one's place, prompt and start time. Open a job's details for its model, settings and seed.
Use Order to sort the list, and tap a job to move or cancel it.

Full screen and the side panel load a lighter picture of each image, sized for the screen. Zooming in loads the image file itself.

## Install and notifications

ComfyShelf can be installed as an app, with its own window and icon, and it can send notifications to your
devices, even while it is closed. Browsers allow both only on a secure address (HTTPS), or at `localhost` on the
machine ComfyShelf runs on. The address on your home network (`http://...:8865`) is not secure, so a phone cannot
install the app from it. Use Tailscale.

**Setting up Tailscale.** Tailscale is free for personal use. It needs a root password.

1. Turn it on in Settings > Access, Tailscale, or run `./shelf tailscale on`.
2. The first time, sign this machine in to Tailscale with the button, or with the link the command prints.
3. If Tailscale says HTTPS certificates are off, turn on HTTPS Certificates on the DNS page of Tailscale's admin
   console, at login.tailscale.com/admin/dns.
4. Install the Tailscale app on your phone or laptop and sign in to the same account.
5. Open the address shown in Settings > Access, like `https://comfyshelf.your-tailnet.ts.net`.

`./shelf tailscale status` says how it is. `./shelf tailscale off` turns it off, and your Tailscale devices can no
longer reach ComfyShelf; the sign-in is kept for next time. Tailscale runs as a container of its own, beside any
Tailscale this machine already runs.

**Installing.** Open the Tailscale address on the device, then Settings > App and notifications, This device,
Install. In Chrome, the menu's Install app does the same. On an iPhone or iPad, use Safari's Share button, then
Add to Home Screen.

**Notifications.** In the same place, turn on Notifications on this device. The browser asks for permission first.
Send a test checks that one arrives. On an iPhone or iPad, install the app first: Apple allows notifications only
in installed apps. While ComfyShelf is open on screen, a notification shows inside the page instead.

Notifications of the same kind add up. A second finished job turns "Job done" into "2 jobs done", with the latest
jobs listed, instead of a second notification. Once dismissed, the count starts again.

Choose what you are told about. Each user chooses for themselves:

| Event | Off unless chosen |
| --- | --- |
| Each job done | yes |
| The queue is done | no |
| Job failed | no |
| Queue waiting for disk space | no |
| Download finished | no |
| Engine stopped | no |

You hear about jobs in your own space and in the shared spaces you are given; root also hears about shared spaces.
Downloads are told to whoever started them. Your devices are listed, and any of them can be removed.

Notifications travel through the push service of each device's browser: Google's for Chrome, Apple's for Safari,
Mozilla's for Firefox. They are encrypted for that device, so the push service cannot read them. Root can turn
this off for everyone: For everyone, Push services.

## Without a connection

What you have already looked at stays readable when the connection drops. This works where the app can be
installed: over HTTPS, or on the machine itself.

- The page opens, with the gallery as it was last read. A notice says the device is offline.
- Images, thumbnails and videos you opened before are shown from the browser's own storage. One you never opened
  cannot be shown.
- Nothing can be changed or queued until the connection is back. The page then reads everything again by itself.

What is kept is yours alone. When someone else signs in on the same browser, or you sign out, what was kept is
thrown away.

## Staying in the app

While you work, the browser's own keys and gestures should not take you out of ComfyShelf. Settings > App and
notifications, **Keep browser shortcuts inside ComfyShelf**, is on unless you turn it off. It is kept per browser.

- **Ctrl+F** (Cmd+F on a Mac) goes to the open tab's own search: the gallery's search, the queue's filter, the canvas's
  node search, Explore's search, or the Tools search. On the Start tab it is the browser's search.
- **Back and forward** move through what you opened, in order: the browser's buttons, a phone's back button or
  gesture, the mouse's side buttons and Alt+Left or Alt+Right. Back first closes what is open (a window, the
  filters sheet, the side panel, a pinned stack, the full-screen view), then returns to the tab before. Back stops
  at the first tab you opened; only the browser's own Back button can still leave from there.
- **The address names the tab** (`#tab=gallery`), so a reload, a bookmark or a link opens there.
- **A sideways swipe** on a trackpad does not go back a page.
- **Alt+1 to Alt+9** opens the first to ninth tab.
- **On the canvas**, Alt+T opens a new workflow and Alt+W closes the current one. A workflow with unsaved changes
  asks first.

Some keys only reach the page in the installed app, in its own window. There, Ctrl+W and Ctrl+T do what Alt+W and
Alt+T do, Ctrl+Tab and Ctrl+Shift+Tab move between tabs, and Ctrl+N does nothing. In a browser tab these keys stay
the browser's. Alt+Tab and your system's own keys are never the page's.

All of these can be changed in [Shortcuts](shortcuts.md).
