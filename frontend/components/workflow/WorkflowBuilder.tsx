"use client";
import { useCallback, useState } from "react";
import {
  ReactFlow,
  addEdge,
  useNodesState,
  useEdgesState,
  Controls,
  Background,
  BackgroundVariant,
  Handle,
  Position,
  Connection,
  Edge,
  Node,
  NodeTypes,
  Panel,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Eye, UserPlus, Clock, CheckCircle, MessageSquare,
  Play, Square, Plus, Trash2, X,
} from "lucide-react";

// ── Node type definitions ──────────────────────────────────────────────

const NODE_TYPES_CONFIG = [
  { type: "startNode", label: "Start", icon: Play, color: "bg-green-900/40 border-green-700", iconColor: "text-green-400" },
  { type: "viewProfileNode", label: "View Profile", icon: Eye, color: "bg-blue-900/40 border-blue-700", iconColor: "text-blue-400" },
  { type: "delayNode", label: "Delay", icon: Clock, color: "bg-gray-800 border-gray-600", iconColor: "text-gray-400" },
  { type: "sendConnectionNode", label: "Send Connection", icon: UserPlus, color: "bg-purple-900/40 border-purple-700", iconColor: "text-purple-400" },
  { type: "checkAcceptedNode", label: "Check Accepted", icon: CheckCircle, color: "bg-yellow-900/40 border-yellow-700", iconColor: "text-yellow-400" },
  { type: "sendDMNode", label: "Send DM", icon: MessageSquare, color: "bg-brand-900/40 border-brand-700", iconColor: "text-brand-400" },
  { type: "endNode", label: "End", icon: Square, color: "bg-red-900/40 border-red-700", iconColor: "text-red-400" },
];

function getConfig(type: string) {
  return NODE_TYPES_CONFIG.find(n => n.type === type) || NODE_TYPES_CONFIG[0];
}

// ── Generic flow node component ──────────────────────────────────────

function FlowNode({ id, type, data, selected }: { id: string; type: string; data: any; selected: boolean }) {
  const cfg = getConfig(type);
  const Icon = cfg.icon;

  return (
    <div className={`min-w-[180px] rounded-xl border-2 p-3 cursor-pointer transition-all ${cfg.color} ${selected ? "ring-2 ring-brand-400 ring-offset-1 ring-offset-gray-950" : ""}`}>
      {type !== "startNode" && <Handle type="target" position={Position.Top} className="!bg-gray-400 !border-gray-600 !w-3 !h-3" />}

      <div className="flex items-center gap-2.5">
        <div className={`p-1.5 rounded-lg bg-black/20`}>
          <Icon className={`w-3.5 h-3.5 ${cfg.iconColor}`} />
        </div>
        <div>
          <p className="text-xs font-semibold text-white leading-tight">{cfg.label}</p>
          <NodeSummary type={type} data={data} />
        </div>
      </div>

      {type !== "endNode" && <Handle type="source" position={Position.Bottom} className="!bg-gray-400 !border-gray-600 !w-3 !h-3" />}
    </div>
  );
}

function NodeSummary({ type, data }: { type: string; data: any }) {
  if (type === "delayNode") return <p className="text-xs text-gray-400">{data.days || 1}d {data.hours || 0}h</p>;
  if (type === "sendConnectionNode" && data.note) return <p className="text-xs text-gray-400 truncate max-w-[120px]">{data.note.slice(0, 30)}...</p>;
  if (type === "sendDMNode" && data.template) return <p className="text-xs text-gray-400 truncate max-w-[120px]">{data.template.slice(0, 30)}...</p>;
  if (type === "checkAcceptedNode") return <p className="text-xs text-gray-400">Timeout: {data.timeout_days || 7}d</p>;
  return null;
}

// Register all node types with a wrapper
function makeNodeComponent(type: string) {
  return (props: any) => <FlowNode {...props} type={type} />;
}

const nodeTypes: NodeTypes = NODE_TYPES_CONFIG.reduce((acc, cfg) => {
  acc[cfg.type] = makeNodeComponent(cfg.type);
  return acc;
}, {} as NodeTypes);

// ── Config panel (shown when a node is selected) ─────────────────────

function NodeConfigPanel({ node, onChange, onDelete }: {
  node: Node;
  onChange: (id: string, data: any) => void;
  onDelete: (id: string) => void;
}) {
  const cfg = getConfig(node.type as string);
  const data = node.data as any;

  function update(key: string, value: any) {
    onChange(node.id, { ...data, [key]: value });
  }

  return (
    <div className="absolute right-4 top-4 w-72 bg-gray-900 border border-gray-700 rounded-xl p-4 shadow-2xl z-10">
      <div className="flex items-center justify-between mb-3">
        <p className="text-sm font-semibold text-white">{cfg.label}</p>
        <button onClick={() => onDelete(node.id)} className="p-1 text-gray-500 hover:text-red-400 transition-colors">
          <Trash2 className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="space-y-3">
        {node.type === "delayNode" && (
          <>
            <div>
              <label className="label">Days to wait</label>
              <input className="input" type="number" min="0" value={data.days ?? 1}
                onChange={e => update("days", parseInt(e.target.value) || 0)} />
            </div>
            <div>
              <label className="label">Additional hours</label>
              <input className="input" type="number" min="0" max="23" value={data.hours ?? 0}
                onChange={e => update("hours", parseInt(e.target.value) || 0)} />
            </div>
          </>
        )}

        {node.type === "sendConnectionNode" && (
          <div>
            <label className="label">Connection note (optional, max 300 chars)</label>
            <textarea className="input min-h-[80px] text-sm"
              placeholder="Hi {{first_name}}, I came across your profile..."
              value={data.note ?? ""}
              onChange={e => update("note", e.target.value.slice(0, 300))} />
            <p className="text-xs text-gray-500 mt-1">Variables: {"{{first_name}}"} {"{{company}}"}</p>
          </div>
        )}

        {node.type === "sendDMNode" && (
          <div>
            <label className="label">Message template</label>
            <textarea className="input min-h-[120px] text-sm"
              placeholder="Hi {{first_name}}, thanks for connecting!..."
              value={data.template ?? ""}
              onChange={e => update("template", e.target.value)} />
            <p className="text-xs text-gray-500 mt-1">AI personalizes this template for each lead. Variables: {"{{first_name}}"} {"{{company}}"} {"{{headline}}"}</p>
          </div>
        )}

        {node.type === "checkAcceptedNode" && (
          <div>
            <label className="label">Timeout (days to wait for acceptance)</label>
            <input className="input" type="number" min="1" max="30" value={data.timeout_days ?? 7}
              onChange={e => update("timeout_days", parseInt(e.target.value) || 7)} />
            <p className="text-xs text-gray-500 mt-1">Lead is marked failed if not accepted after this many days</p>
          </div>
        )}

        {(node.type === "startNode" || node.type === "viewProfileNode" || node.type === "endNode") && (
          <p className="text-xs text-gray-500">No configuration needed for this step.</p>
        )}
      </div>
    </div>
  );
}

// ── Main WorkflowBuilder component ────────────────────────────────────

interface Props {
  initialWorkflow: { nodes: Node[]; edges: Edge[] };
  onChange: (workflow: { nodes: Node[]; edges: Edge[] }) => void;
}

export default function WorkflowBuilder({ initialWorkflow, onChange }: Props) {
  const [nodes, setNodes, onNodesChange] = useNodesState(initialWorkflow?.nodes ?? []);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialWorkflow?.edges ?? []);
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);

  const onConnect = useCallback((params: Connection) => {
    setEdges(eds => {
      const newEdges = addEdge({ ...params, type: "smoothstep" }, eds);
      onChange({ nodes, edges: newEdges });
      return newEdges;
    });
  }, [nodes, onChange]);

  const handleNodesChange = useCallback((changes: any) => {
    onNodesChange(changes);
    // Update selected node ref
    const updated = nodes.map(n => {
      const change = changes.find((c: any) => c.id === n.id && c.type === "select");
      if (change) return { ...n, selected: change.selected };
      return n;
    });
    const sel = updated.find(n => n.selected) ?? null;
    setSelectedNode(sel);
  }, [nodes, onNodesChange]);

  function notifyChange(ns: Node[], es: Edge[]) {
    onChange({ nodes: ns, edges: es });
  }

  function addNode(type: string) {
    const cfg = getConfig(type);
    const id = `${type}_${Date.now()}`;
    const newNode: Node = {
      id,
      type,
      data: { label: cfg.label },
      position: { x: 250 + Math.random() * 100, y: 100 + nodes.length * 120 },
    };
    const newNodes = [...nodes, newNode];
    setNodes(newNodes);
    notifyChange(newNodes, edges);
  }

  function updateNodeData(id: string, data: any) {
    const newNodes = nodes.map(n => n.id === id ? { ...n, data } : n);
    setNodes(newNodes);
    notifyChange(newNodes, edges);
    if (selectedNode?.id === id) setSelectedNode({ ...selectedNode, data });
  }

  function deleteNode(id: string) {
    const newNodes = nodes.filter(n => n.id !== id);
    const newEdges = edges.filter(e => e.source !== id && e.target !== id);
    setNodes(newNodes);
    setEdges(newEdges);
    setSelectedNode(null);
    notifyChange(newNodes, newEdges);
  }

  const selNode = nodes.find(n => n.selected) ?? null;

  return (
    <div className="relative w-full h-full" style={{ background: "#030712" }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={handleNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.3 }}
        onNodeClick={(_, node) => setSelectedNode(node)}
        onPaneClick={() => setSelectedNode(null)}
        style={{ background: "#030712" }}
        defaultEdgeOptions={{ type: "smoothstep", style: { stroke: "#4b5563", strokeWidth: 2 } }}
      >
        <Controls className="!bg-gray-900 !border-gray-700" />
        <Background variant={BackgroundVariant.Dots} color="#1f2937" />

        {/* Node palette */}
        <Panel position="top-left">
          <div className="bg-gray-900 border border-gray-700 rounded-xl p-3 shadow-2xl space-y-1.5 w-52">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">Add Step</p>
            {NODE_TYPES_CONFIG.map(cfg => {
              const Icon = cfg.icon;
              return (
                <button key={cfg.type} onClick={() => addNode(cfg.type)}
                  className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg hover:bg-gray-800 transition-colors text-left group">
                  <div className={`p-1 rounded ${cfg.color} border`}>
                    <Icon className={`w-3 h-3 ${cfg.iconColor}`} />
                  </div>
                  <span className="text-xs text-gray-300 group-hover:text-white transition-colors">{cfg.label}</span>
                  <Plus className="w-3 h-3 text-gray-600 group-hover:text-gray-400 ml-auto" />
                </button>
              );
            })}
          </div>
        </Panel>
      </ReactFlow>

      {/* Config panel for selected node */}
      {selNode && (
        <NodeConfigPanel
          node={selNode}
          onChange={updateNodeData}
          onDelete={deleteNode}
        />
      )}
    </div>
  );
}
