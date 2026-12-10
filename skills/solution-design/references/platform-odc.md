# OutSystems Developer Cloud (ODC): what we map to

The default target. Use these names in `platformMapping.buildingBlock`, `screenMap.buildingBlocks`
and the architecture. Each fact below was read from the official page in the table on
09 October 2026 (`date` is the page's own last updated date). With web research on, the
solution-architect agents re-read them and look for newer pages; with it off, cite these sources
as they are (copy the row into `sources` with `accessed` set to the date in the table) and mark
anything else `illustrative`.

| id to copy | page | url | updated |
|---|---|---|---|
| ODC-PATTERNS | Patterns | https://success.outsystems.com/documentation/outsystems_developer_cloud/building_apps/user_interface/patterns/ | 2025-04-11 |
| ODC-CHARTS | Charts extensibility | https://success.outsystems.com/documentation/outsystems_developer_cloud/building_apps/user_interface/charts_extensibility/ | 2026-08-27 |
| ODC-LIBS | Libraries | https://success.outsystems.com/documentation/outsystems_developer_cloud/building_apps/libraries/ | 2026-09-06 |
| ODC-ARCH | App architecture in ODC | https://success.outsystems.com/documentation/outsystems_developer_cloud/app_architecture/ | 2026-07-07 |
| ODC-WELL | Design a well-architected app | https://success.outsystems.com/documentation/outsystems_developer_cloud/app_architecture/building_a_well_architected_app/ | 2026-07-07 |
| ODC-EDA | About event-driven architecture | https://success.outsystems.com/documentation/outsystems_developer_cloud/building_apps/about_event_driven_architecture/ | 2025-12-19 |
| ODC-DBEV | Database events (OnCreate, OnUpdate, OnDelete), product update | https://www.outsystems.com/product-updates/database-event-triggers | 2026-03-04 |
| ODC-TIMERS | Use Timers | https://success.outsystems.com/documentation/outsystems_developer_cloud/building_apps/use_timers/ | 2025-05-16 |
| ODC-LOGIC | Application logic (REST consume and expose, token-based authentication) | https://success.outsystems.com/documentation/outsystems_developer_cloud/building_apps/application_logic/ | 2024-12-17 |
| ODC-USERS | User management in ODC | https://success.outsystems.com/documentation/outsystems_developer_cloud/user_management/ | 2026-08-12 |
| ODC-IDP | External IdP login with custom identifiers, product update | https://www.outsystems.com/product-updates/odc-external-idp-login | 2025-06-30 |
| ODC-SYD | ODC expands to Sydney, product update | https://www.outsystems.com/product-updates/odc-sydney-region | 2023-05-17 |
| ODC-MOBILE | Mobile apps | https://success.outsystems.com/documentation/outsystems_developer_cloud/building_apps/mobile_apps/ | 2026-09-07 |
| ODC-UI | User interface | https://success.outsystems.com/documentation/outsystems_developer_cloud/building_apps/user_interface/ | 2025-04-11 |

## Concepts, in a sentence each

- **Apps** are top-level assets with their own lifecycle; publishing packages each app into its own
  container, so apps scale independently (ODC-ARCH). Web apps, mobile apps and libraries are the
  asset types (ODC-LIBS, ODC-MOBILE).
- **Libraries** hold reusable UI and logic: server actions, client actions, UI blocks, themes and
  utilities. They are stateless and cannot persist data; using one is a strong dependency, and a
  library change can break its consumers (ODC-LIBS, ODC-ARCH). Good library candidates: the theme,
  a connector to an external API (the official example has a connector library), shared UI blocks.
- **Service actions and public entities**: apps consume another app's service actions or public
  entities, a weak dependency, available within the same portfolio (ODC-ARCH).
- **Well-architected**: disclose business concepts, organise bounded contexts, give each one
  owner, then assemble apps and libraries; one team, one owner and one sponsor start with one app
  (ODC-WELL). Integrate external systems by consuming REST APIs (ODC-WELL).
- **Events**: producer apps trigger events, consumer apps subscribe, asynchronously, for
  decoupling (ODC-EDA). Since March 2026, entity OnCreate, OnUpdate and OnDelete can trigger events
  (ODC-DBEV). Use them so notifications and feeds never slow a screen.
- **Timers** run asynchronous logic on a schedule or on demand; default timeout 20 minutes, up to
  three automatic retries, one instance of each timer at a time (ODC-TIMERS). Nightly batches,
  polling fallbacks.
- **REST**: consume REST APIs, expose REST APIs with token-based authentication (ODC-LOGIC). SOAP
  and mTLS are covered through custom code (ODC-LOGIC lists "Supporting SOAP" and "Supporting
  mTLS" under external libraries).
- **Identity**: built-in Identity Service or external identity providers through OpenID Connect,
  SAML 2.0 and social logins, assigned per organisation or stage, not per app; end-user roles and
  groups (ODC-USERS). External IdP login can use custom identifiers such as an employee id
  (ODC-IDP).
- **Hosting and data residency**: fully managed on AWS; the Sydney region was opened to support
  Australian data residency needs (ODC-SYD). Say "confirm the tenant is created in the region"
  rather than promising residency of every service.
- **Mobile**: native iOS and Android packages from the ODC Portal through MABS 12, with Capacitor
  recommended for new apps; progressive web apps; device features (camera, GPS, barcode) through
  plugins (ODC-MOBILE). Offline sync is designed with one of the documented patterns: read-only,
  read and write with last write wins, with conflict detection, or one-to-many (ODC-MOBILE lists
  them).
- **AI**: agentic apps are built in ODC and consumed through a `Call<AgentName>` service action
  (ODC-ARCH). Show later-phase AI as a marked chip; name this as the likely shape, never as built.

## OutSystems UI pattern names (ODC-PATTERNS)

Use these exact names.

| category | patterns |
|---|---|
| Adaptive | Columns, Gallery, Display on Device, Master Detail |
| Content | Accordion, Alert, Blank Slate, Card, Card Item, Card Sectioned, Chat Message, Flip Content, Floating Content, List Item Content, Section, Card Background, Section Group, Tag, Tooltip, User Avatar |
| Interaction | Action Sheet, Animate, Animated Label, Bottom Sheet, Carousel, OutSystems Data Grid for ODC, Date Picker, Date Picker Range, Dropdown Search, Dropdown Tags, Floating Actions, Input with Icon, Lightbox Image, Month Picker, Map, Notification, Range Slider, Range Slider Interval, Scrollable Area, Search, Sidebar, Stacked Cards, Time Picker, Video |
| Navigation | Bottom Bar Item, Breadcrumbs, Pagination, Section Index, Submenu, Tabs, Timeline Item, Wizard |
| Numbers | Badge, Counter, Icon Badge, Progress Bar, Progress Circle, Rating |
| Utilities | Align Center, Button Loading, Center Content, Inline SVG, Margin Container, Mouse Events, Separator, Swipe Events, Touch Events |

Charts (ODC-CHARTS): Area Chart, Bar Chart, Column Chart, Donut Chart, Line Chart, Pie Chart, Radar
Chart, with ChartXAxis, ChartYAxis, ChartLegend and ChartSeriesStyling. Screens also use the
standard widgets (Container, List, Table, Form, Input, Button, Popup, Icon); name them as widgets.
OutSystems UI has **no scheduler, calendar board or drag and drop pattern**: a time board is a
custom block (JavaScript for drag), or a Forge component to evaluate.

## Gallery kind to ODC building block (the seed's defaults; adjust per app)

| kind | building block | notes |
|---|---|---|
| appShell | Side menu layout from the theme, Submenu pattern; Bottom Bar Item in a mobile app | menu items by end-user role |
| roleSwitcher | not built: sign-in through the identity provider and end-user roles | a demo affordance only |
| roleLens | Alert pattern shown from role checks | optional in production |
| button | Button widget, Button Loading pattern | theme button styles |
| statusChip | Tag pattern; Badge for counts | |
| card | Card, Card Sectioned | |
| list | List widget with List Item Content | |
| table | Table widget, or OutSystems Data Grid for ODC to edit in place | |
| recordCard | Card Item in a List | drag needs JavaScript |
| schedule, scheduleBlock | custom block in the theme library | Forge scheduler to evaluate |
| notice | Alert | |
| toast | Notification pattern | undo is a client action plus a service action |
| dialog | Popup widget | |
| emptyState | Blank Slate | |
| kpiTile | Card with Counter | aggregates |
| barList, chart | Bar Chart, Column Chart, Line Chart | |
| meter, progressRing | Progress Bar, Progress Circle | |
| timeline, stepList | Timeline Item | |
| mobileTaskCard | Card Sectioned, Action Sheet | mobile app |
| segmented | Tabs pattern or a Button Group widget | |
| commandPalette | Search pattern in a Popup | shortcut needs JavaScript |
| aiPreview | Tag now; an agentic app later | `Call<AgentName>` service action |
| form | Form widget with built-in validation, Input with Icon, Date Picker | |
| menu | Action Sheet (mobile), Submenu | |
| integrationStatus | List Item Content with Tag | reads an integration log entity |
| photoCapture | camera plugin in the mobile app | offline: last write wins |

## Fit areas: what to look for

| area | ask | typical verdict |
|---|---|---|
| identity | Which identity provider do they use (Microsoft Entra ID, Okta, other)? Do outside users (clients, drivers) need their own sign-in? | good when OIDC or SAML 2.0 |
| hosting | Any rule against managed public cloud? | good; risk only when they require their own data centre (then O11 self-managed) |
| dataResidency | Which country must data stay in? Is there an ODC region there? | good with a matching region; open otherwise |
| integration | Each system in reqs.json: does it have an API, files or a database? | workable until the interface is known |
| mobile | Native app, PWA, or responsive web? Device features? | good |
| offline | Who loses signal, and what must still work? Which sync pattern? | workable: it is designed |
| scale | Volumes, peaks, the busiest feed | good for most line-of-business apps |
