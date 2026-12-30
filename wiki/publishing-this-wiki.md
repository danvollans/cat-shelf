---
title: How this wiki is published
description: From the wiki folder on GitHub to Wiki.js, and the settings to enter
published: true
editor: markdown
---

These pages are written in the `wiki` folder of the project on GitHub. Wiki.js copies them from there. To change a page, change it on GitHub, not in the wiki: the next change from GitHub replaces what was edited here.

## How it works

Wiki.js can't use a single folder of a repository. So whenever something in the `wiki` folder changes on `main`, a small job on GitHub ([publish-wiki.yml](https://github.com/danvollans/cat-shelf/blob/main/.github/workflows/publish-wiki.yml)) copies that folder to a branch of its own, called `wiki`. Wiki.js follows that branch, and never sees the program or its thousands of pictures as pages.

Wiki.js only **pulls**. It can't write anything back, so nothing done in the wiki can touch the program.

## Set up a new site

**Wiki.js 3** can hold several sites. In the administration area, open **Sites**, choose **New Site**, and enter the hostname of the new wiki. Then select that site for the steps below.

**Wiki.js 2** has one site per installation, so the new wiki needs a second Wiki.js with its own database.

Either way, point the new hostname at the Wiki.js server in your DNS, and in your reverse proxy if you use one.

## Storage settings

In the administration area, open **Storage**, turn on **Git**, and enter:

| Setting | Value |
| --- | --- |
| Authentication Type | Basic |
| Repository URI | `https://github.com/danvollans/cat-shelf.git` |
| Branch | `wiki` |
| Username, Password | Leave empty. The repository is public. |
| Verify SSL Certificate | On |
| Sync Direction | **Pull only** (**Pull** in version 2). Never one that pushes. |
| Local Repository Path | A folder that no other site uses, such as `./data/repo-cat-shelf` |

Leave the rest as it is and apply. Then run **Import Everything** once, at the bottom of the same page. After that, changes arrive by themselves every few minutes.

If the new site asks readers to log in and you don't want that, give guests permission to read its pages and files, as on your other sites.

The first sync takes a while and needs about 800 MB of disk space, because Git also downloads the other branches of the project.

## Write a page

- Put a `.md` file in the `wiki` folder. Its name becomes its address: `my-page.md` becomes `/my-page`.
- Start it with the same four lines between `---` as the other pages. Wiki.js takes the title from there, so don't repeat it as a heading.
- Link to other pages with their file name, such as `[All options](options.md)`. That works on GitHub and in the wiki.
- Put pictures in `wiki/images` and use them as `![What it shows](images/picture.jpg)`.
