# HouseCairn for Home Assistant

<p align="center"><img src="custom_components/housecairn/brand/logo@2x.png" alt="HouseCairn" width="320"></p>

**Your home's upkeep, remembered for you.**

[HouseCairn](https://github.com/HouseCairn/housecairn) remembers the recurring
upkeep of each room and appliance, keeps your repairs and projects with their
quotes and contractors, and shows what your home costs you in a year. Free
software you host yourself, no telemetry, no outside account.

This integration brings HouseCairn's tasks into Home Assistant: see what is
overdue on a dashboard, check it off there, and let a leak sensor report the
problem in the right room. For Home Assistant users who run HouseCairn, on its
own server or as the [Home Assistant app](https://github.com/HouseCairn/home-assistant-addons).

**[Install with HACS](#install)** (button below) &nbsp;·&nbsp;
**[No HouseCairn yet? Try the demo](https://demo.housecairn.app)**

[![CI](https://github.com/HouseCairn/home-assistant-housecairn/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HouseCairn/home-assistant-housecairn/actions/workflows/ci.yml?query=branch%3Amain)
[![Validate](https://github.com/HouseCairn/home-assistant-housecairn/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/HouseCairn/home-assistant-housecairn/actions/workflows/validate.yml?query=branch%3Amain)
[![HACS: custom repository](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories/)
![Home Assistant 2026.10 or later](https://img.shields.io/badge/Home%20Assistant-2026.10%2B-41BDF5.svg)
[![License: AGPL-3.0-only](https://img.shields.io/badge/license-AGPL--3.0--only-blue.svg)](LICENSE)
![status: beta](https://img.shields.io/badge/status-beta-orange.svg)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=HouseCairn&repository=home-assistant-housecairn&category=integration)

> [!WARNING]
> HouseCairn is beta software. Expect bugs and breaking changes between versions.
> Back up your HouseCairn instance before every upgrade, of HouseCairn or of this integration.

No screenshot yet: none has been taken in a real Home Assistant instance.

The full description is in the [guide](docs/guide.md); HouseCairn's own
documentation is at <https://docs.housecairn.app>.

## What it does

- **One device per home**, with four sensors: overdue tasks, tasks due today,
  next due date, stock items below their threshold.
- **A to-do list per home**, named **Tasks**: open tasks overdue, due today or
  due in the next 14 days, with their date and room, then the open tasks
  without a date, then the tasks done in the last seven days (checked).
- **A calendar per home**, named **Tasks** (on `main`, in the next version):
  each open task with a date is an all-day event, with its room, in the
  calendar dashboard and in automations.
- **Mark a task done** by checking it: HouseCairn records it today and creates
  the next time of a repeating task. Unchecking a task done in the last
  seven days takes the "Done" back.
- **An action to report a problem**: `housecairn.report` creates a report in
  HouseCairn from an automation, without ever making a duplicate (example in
  the [guide](docs/guide.md#action-report-a-problem)). Given the entity that saw
  the problem, it finds the room by the area of the entity and the equipment by its
  device, and can add the device to the room when it is missing
  ([how](docs/guide.md#where-the-report-goes)).
- **Two blueprints**: report when an entity stays in a state (a leak, a boiler
  fault) or when a value stays below a threshold (a battery), with an import
  button ([blueprints](docs/guide.md#blueprints)).
- **A HouseCairn API token, never a Home Assistant token**: limited to the homes
  and rights you choose in HouseCairn, revocable there at any time.
- **Reauthentication** when the token expires or is revoked: Home Assistant asks
  for a new one.
- **Diagnostics** without the token, the address, or the names of the home,
  rooms, equipment, tasks and stock items.
- English and French.

## Install

1. In HACS, open the top-right menu, choose **Custom repositories**, add
   `https://github.com/HouseCairn/home-assistant-housecairn` with the type
   **Integration** (or use the button above).
2. Install **HouseCairn**, then restart Home Assistant.
3. In HouseCairn, open **More** > **Me** > **API tokens** > **Create a token**:
   a name (such as "Home Assistant"), the rights **Read** and **Write** (Write
   is needed to mark tasks done, take a "Done" back and report a problem; Read
   alone gives a read-only list), the **home** to show, and how long it lasts.
   Copy the token: it is shown once.
4. In Home Assistant, go to **Settings** > **Devices & services** >
   **Add integration**, pick **HouseCairn**, and enter the address of
   HouseCairn (such as `https://housecairn.example.com`, with its path if it is
   served under one) and the token. The integration checks both before saving.
   With the HouseCairn app of Home Assistant, **HouseCairn (Home Assistant
   app)** is already offered there: choose **Add** and paste the token, no
   address needed.

Without HACS, copy `custom_components/housecairn` into the `custom_components`
folder of your Home Assistant configuration and restart. Details, including a
token bound to several homes and a home that requires a sign-in provider:
[Setup](docs/guide.md#setup).

## Requirements

- Home Assistant 2026.10 or later.
- A HouseCairn instance reachable from Home Assistant, version 0.1.0 or later.
- With the [HouseCairn app](https://github.com/HouseCairn/home-assistant-addons)
  for Home Assistant: nothing more. A version of the app that announces itself
  is found on its own and only asks for the token
  ([how](docs/guide.md#the-housecairn-app-of-home-assistant)); an older one
  needs an address that reaches it without Home Assistant's interface, such as
  its port (ingress addresses only work in a browser).

## Known limits

- **Nothing but "Done", "Undo" and the report from Home Assistant**: no new
  task, no rename, no new date, no deletion; plan and change tasks in
  HouseCairn.
- **Tasks due more than 14 days ahead** are not in the to-do list; tasks done
  more than seven days ago are not either. Undoing a "Done" is refused when
  the next time of a repeating task has been changed since.
- **A home that requires a sign-in provider** needs a token created while signed
  in through that provider; otherwise HouseCairn refuses it
  ([how](docs/guide.md#a-home-that-requires-a-sign-in-provider)).
- **A repeating task done lately is listed twice** under the same title (open
  and checked): an automation must use the `uid` of the item.
- **HouseCairn counts at most twenty waiting reports** per person and per home.
- **The room is found by name**: the area in Home Assistant and the room in
  HouseCairn must have the same name (case, accents and spaces aside). No room
  is ever created; no match, or several, gives a report without a place. Adding
  a device as equipment needs a person who may change the home (not a viewer).
- **Polling every five minutes** (five requests); the list is read again right
  after a task is marked done or taken back.
- **"Today" is the date in Home Assistant's time zone**, while HouseCairn decides
  what is overdue in its own: use the same time zone for both.
- **The calendar shows the next time of each repeating task**, not the
  ones after it (HouseCairn schedules them when the previous one is done), and no
  task without a date. It is read only.
- **No other action than `housecairn.report`**: planned in
  [docs/plan.md](docs/plan.md).

## Project status

**Beta.** The latest version is 0.3.1: sensors, the to-do list with "Done" and
"Undo", tasks without a date, the `housecairn.report` action and two blueprints;
the calendar is in the next one. It needs HouseCairn 0.1.0 or later. Expect
changes from one 0.x version to the next; the [changelog](CHANGELOG.md) says
what changed.

## Privacy and security

- The integration talks to the address you entered, or the one the HouseCairn
  app announced, and nowhere else: no
  telemetry, no tracker, no dependency beyond Home Assistant itself.
- The token is stored in the configuration entry only, never written to the
  logs, and redacted from the diagnostics. The TLS certificate of the server is
  verified by default.
- Report a vulnerability as described in HouseCairn's
  [SECURITY.md](https://github.com/HouseCairn/housecairn/blob/main/SECURITY.md),
  not in a public issue.

## Contributing

Issues and pull requests are welcome. Contributions follow HouseCairn's
[CONTRIBUTING.md](https://github.com/HouseCairn/housecairn/blob/main/CONTRIBUTING.md):
the [Contributor License Agreement](https://github.com/HouseCairn/housecairn/blob/main/CLA.md)
and a `Signed-off-by` line on each commit. AI coding agents start with
HouseCairn's [AGENTS.md](https://github.com/HouseCairn/housecairn/blob/main/AGENTS.md)
and this repository's [plan](docs/plan.md). How to run the checks:
[Development](docs/guide.md#development).

This integration is developed with an AI coding agent, under human review. Each
pull request says which tool was used.

## The HouseCairn repositories

- [housecairn](https://github.com/HouseCairn/housecairn): the web application, to install first.
- [home-assistant-addons](https://github.com/HouseCairn/home-assistant-addons): HouseCairn as a Home Assistant app (add-on).
- [home-assistant-housecairn](https://github.com/HouseCairn/home-assistant-housecairn): the Home Assistant integration (HACS) (this repository).
- [housecairn-mobile](https://github.com/HouseCairn/housecairn-mobile): the phone app for iOS and Android, iPhone beta on TestFlight, not on the stores yet.
- [housecairn-relay](https://github.com/HouseCairn/housecairn-relay): the relay for the end-to-end encrypted household sync of the phone app, in development.
- [website](https://github.com/HouseCairn/website): the site <https://housecairn.app>.

Website: <https://housecairn.app>. Documentation, in English and French:
<https://docs.housecairn.app>.

## License

Housecairn, by Robvred. Copyright (C) 2026 Robvred.
[AGPL-3.0-only](LICENSE), like HouseCairn, with the additional terms of
[NOTICE](NOTICE).
