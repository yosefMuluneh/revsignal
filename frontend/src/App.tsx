import { Activity, ArrowUpRight, BrainCircuit, Radar, ShieldCheck } from "lucide-react";

const capabilities = [
  { icon: Radar, title: "Company research", detail: "Collect public signals from traceable sources." },
  { icon: ShieldCheck, title: "Evidence evaluation", detail: "Separate supported facts from assumptions." },
  { icon: BrainCircuit, title: "Opportunity intelligence", detail: "Turn relevant signals into actionable hypotheses." },
];

export default function App() {
  return <main className="shell">
    <nav className="nav"><a className="brand" href="#"><span className="brand-mark">R</span> revsignal</a><span className="status"><span /> Foundation build</span></nav>
    <section className="hero">
      <p className="eyebrow"><Activity size={14} /> REVENUE INTELLIGENCE, GROUNDED IN EVIDENCE</p>
      <h1>Know the signal.<br /><span>Act with confidence.</span></h1>
      <p className="intro">RevSignal researches companies, evaluates evidence, and surfaces relevant B2B opportunities — with a human in control.</p>
      <div className="notice"><span className="pulse" /> Research workspace is being built. Agent workflows are not enabled yet.</div>
    </section>
    <section className="capabilities">{capabilities.map(({ icon: Icon, title, detail }) => <article className="capability" key={title}><div className="icon"><Icon size={19} /></div><h2>{title}</h2><p>{detail}</p><span className="coming">PLANNED <ArrowUpRight size={13} /></span></article>)}</section>
    <footer>REVSIGNAL <span>·</span> Evidence first. Human approved.</footer>
  </main>;
}
