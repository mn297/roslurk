# ADR-129: A service's and an action's parts are types of the built-in database; the page asks for them by type name

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-065](ADR-065-built-in-message-database.md) and
[ADR-113](ADR-113-one-message-database-for-four-distributions.md) (what the database holds) and
[ADR-056](ADR-056-page-names-topics-on-ws.md) (a third page message).

## Date
2026-12-01

## Context
The owner clicked `/move_action` in the topic table and asked why `moveit_msgs` has no definition. Every
`moveit_msgs/msg/` topic had one. The action rows had none, and neither did any service:

- The database held `.msg` files only. The folders of `--msgs` and `AMENT_PREFIX_PATH` were read for `.msg` only.
- The action panel drew no definition, and a service is a line of a node's panel with no definition either.

Measured on 2026-12-01, read only, on domains 41 and 42 (`tools/demo_systems.py`, Fast DDS and Cyclone DDS, Jazzy):

- Each service and action endpoint, reader or writer, announces a RIHS01 hash in its USER_DATA, as a topic's writer
  does. A service's endpoints announce the hash of `X_Request` or `X_Response`.
- An action's endpoints announce the hashes of `X_SendGoal_Request`, `X_GetResult_Response`, `X_FeedbackMessage`.
  Each of those holds one of the parts `X_Goal`, `X_Result` and `X_Feedback`.
- 23 of the `.srv` and `.action` files that Humble and Jazzy both have differ in text. So the text must follow the
  distribution, as ADR-113 says for messages.
- Of the 43 service and action types on the owner's three live domains, the message packages hold all but
  `std_srvs/srv/Trigger`.

## Decision
- A part is a type with the name rosidl gives it: `pkg/srv/X_Request`, `pkg/srv/X_Response`, `pkg/action/X_Goal`,
  `pkg/action/X_Result`, `pkg/action/X_Feedback`. Its text is the section of the `.srv` or `.action` file between
  the `---` lines. The database's layout does not change; it gains these entries.
- The hash of a part's entry is the hash its endpoints announce: the part's own for a service, the carrier's
  (`X_SendGoal_Request`, `X_GetResult_Response`, `X_FeedbackMessage`) for an action. So `builtin_choice` picks a
  part's text by the announced hash with no new rule.
- The observer keeps each endpoint's announced hash in `RawEndpoint.type_hash`. The snapshot does not carry it.
- The page sends `define` with a `ros_type`. The server answers one `definitions` message per part, and only when a
  service or an action of its snapshot has that type. A page still cannot name a file.
- The page draws `goal`, `result` and `feedback` in an action's panel. In a node's panel each service is a closed
  fold; opening it draws `request` and `response`. The setting `panelType` hides both.
  The nested types start folded, unlike a topic's: `MoveGroup_Goal` unfolded is several screens long.
- The page does not check a part's hash. It says `not checked: no message read`.
- The message packages gain `std_srvs`, in all five environments.

## Alternatives Considered
### Use `inspect` with the action's name
A topic, a service and an action can share one name, and `inspect` steers taps. Rejected.

### Store the carriers and check their hash in the page
The page could hash `X_SendGoal_Request` with its own RIHS01 code. Rejected for now: the page decodes no service or
action message, so a wrong text cannot decode wrong bytes. It would need three more entries per action.

### A panel for each service
A service has no element on the canvas to select. A fold in the node's panel needs none.

## Consequences
- `serve --from FILE` and a fake source announce no hash, so a part comes from the oldest distribution that holds it,
  and the panel names it, as for a topic with no hash.
- Feedback and status topics of an action (`/X/_action/feedback`) stay without a definition: they are hidden topics,
  and the action's panel shows the feedback.
- Rolling has one service the four stored distributions lack, `rosbag2_interfaces/srv/GetSubscribedTopics`: S1011 names
  its two parts. Every other Rolling hash is one the database holds, so Rolling stays unstored.
- The database grows from 103 253 to 145 163 bytes.
- `--msgs` folders and `AMENT_PREFIX_PATH` hold custom services and actions too, read from `.srv` and `.action`.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1040 to R1043) and
  [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (`define`).
