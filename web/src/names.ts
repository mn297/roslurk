/**
 * Apply the CLI's name rules on the page: hidden names, infrastructure topics, namespace prefixes and source labels.
 *
 * The cards, the inspect panel, the doctor and the status bar read these, so one rule hides a name in all of them.
 * Nothing here imports React, React Flow or elkjs.
 */
import { INFRA_TOPICS, PARAMETER_SERVICES, type Snapshot } from './wire'

/** Tell whether a name has a segment that starts with `_`, which marks a hidden node, topic or action. */
export const hasHiddenSegment = (name: string) => name.split('/').some((segment) => segment.startsWith('_'))
/** Tell whether a topic is infrastructure: one of the five ROS plumbing topics, or a hidden name. */
export const isInfraTopic = (name: string) => INFRA_TOPICS.has(name) || hasHiddenSegment(name)
/** Tell whether a service is infrastructure: a parameter or type-description service of a node, or a hidden name. */
export const isInfraService = (name: string) => PARAMETER_SERVICES.has(name.slice(name.lastIndexOf('/') + 1)) || hasHiddenSegment(name)

/** List "/a", "/a/b" for namespace "/a/b"; the root "/" has none. */
export function prefixes(namespace: string): string[] {
  const parts = namespace.split('/').filter(Boolean)
  return parts.map((_, i) => '/' + parts.slice(0, i + 1).join('/'))
}

/** Name a source as the CLI does: `dds:77` or `zenoh:80` for a domain, `fake` for a fake source. */
export const sourceLabel = (source: Snapshot['source']) =>
  source.transport === 'fake' ? source.transport : `${source.transport}:${source.domain}`

/** Count the snapshot's nodes and topics that the hidden-name and infrastructure rules keep. */
export function visibleCounts(snapshot: Snapshot, showInfrastructure: boolean) {
  return {
    nodes: snapshot.nodes.filter((node) => showInfrastructure || !hasHiddenSegment(node.id)).length,
    topics: snapshot.topics.filter((topic) => showInfrastructure || !isInfraTopic(topic.name)).length,
  }
}

/**
 * Count what the quick filters would show: the services and actions the infrastructure rule lets through, and the
 * nodes, topics and services it hides.
 */
export function filterCounts(snapshot: Snapshot, showInfrastructure: boolean) {
  const all = visibleCounts(snapshot, true)
  const kept = visibleCounts(snapshot, false)
  const hiddenServices = snapshot.services.filter((service) => isInfraService(service.name)).length
  return {
    services: snapshot.services.length - (showInfrastructure ? 0 : hiddenServices),
    actions: snapshot.actions.filter((action) => showInfrastructure || !hasHiddenSegment(action.name)).length,
    infra: all.nodes - kept.nodes + all.topics - kept.topics + hiddenServices,
  }
}
