# OutSystems 11 (O11): what we map to

The alternative when the customer already runs OutSystems 11 or needs self-managed hosting. The
rows in the first table were read from the official pages on 09 October 2026; cite them as they
are with web research off. Everything under "From general knowledge" must be confirmed in the
current documentation by a solution-architect agent before it is cited, or marked `illustrative`.

| id to copy | page | url | updated |
|---|---|---|---|
| O11-CANVAS | The Architecture Canvas | https://success.outsystems.com/documentation/11/app_architecture/designing_the_architecture_of_your_outsystems_applications/the_architecture_canvas/ | 2025-04-16 |
| O11-PATTERNS | Patterns (OutSystems UI) | https://success.outsystems.com/documentation/11/developing_an_application/design_ui/patterns/ | 2026-09-12 |
| O11-OFFLINE | Offline data sync patterns | https://success.outsystems.com/documentation/11/developing_an_application/use_data/offline/offline_data_sync_patterns/ | 2025-04-11 |

## Verified

- **Architecture Canvas** (O11-CANVAS): modules are placed in layers, End-user, Core and Foundation,
  each capturing a different nature of functionality. The Orchestration layer of OutSystems 10 was
  removed in O11 because screen destinations became weak references.
- **OutSystems UI** (O11-PATTERNS): the same Reactive and mobile pattern families as ODC (Adaptive,
  Content, Interaction, Navigation, Numbers, Utilities: Columns, Master Detail, Accordion, Alert,
  Card, Tooltip, Action Sheet, Carousel, Date Picker, Bottom Sheet, Breadcrumbs, Pagination, Tabs,
  Wizard, Badge, Counter, Progress Bar, Rating, Separator and more), plus a separate Traditional Web
  set (for example Layout Side Menu, Layout Top Menu, Responsive Table, Fieldset, Modal).
- **Offline sync** (O11-OFFLINE): five patterns: Read-only data; Read-only data optimized;
  Read / write data last write wins; Read / write data with conflict detection; Read / write data
  one-to-many.

## From general knowledge (confirm before citing)

- Apps are made of **modules**: an End-user module per app front end, Core modules for business
  entities and services, Foundation modules for themes, connectors and integrations.
- Built in **Service Studio**; custom C# code as **extensions** built in Integration Studio; the
  **LifeTime** console deploys between environments.
- Hosting as **OutSystems Cloud** (managed by OutSystems) or **self-managed** on the customer's
  infrastructure: the main reason to choose O11 over ODC.
- Identity through the **Users** application, with external identity providers configured there.
- Long-running workflows with **Business Process Technology** (processes and human activities).
- Mobile apps built through the **Mobile Apps Build Service**, with **local storage entities**
  for offline.

## Gallery kind to O11 building block (the seed's defaults)

| kind | building block |
|---|---|
| appShell | LayoutSideMenu from OutSystems UI, Submenu pattern; an End-user module |
| list, table | List widget with List Item Content; Table widget or OutSystems Data Grid |
| card, recordCard | Card, Card Item, Card Sectioned |
| statusChip | Tag pattern; Badge for counts |
| notice, toast, dialog | Alert pattern; feedback message or Notification; Popup widget |
| emptyState | Blank Slate pattern |
| meter, progressRing | Progress Bar, Progress Circle |
| timeline, stepList | Timeline Item pattern |
| form | Form widget with built-in validation |
| chart, barList, kpiTile | OutSystems Charts; Card with Counter |
| schedule | a custom block in a Foundation UI module, or a Forge component to evaluate |

## Mapping the architecture

| ODC word | O11 word |
|---|---|
| app (web or mobile) | End-user module or application |
| library (theme, UI blocks) | Foundation module (theme, UI patterns) |
| library (connector) | Foundation module wrapping the integration |
| app owning entities and service actions | Core module exposing entities and service actions |
| event | (confirm) a timer, BPT process or Forge event pattern |

When the target is O11, write `architecture.apps` as the applications and name each module's layer
in its purpose ("Core module: jobs, drivers and the dispatch rules").
