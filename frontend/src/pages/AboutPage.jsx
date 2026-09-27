import {
  Sparkles,
  BrainCircuit,
  Search,
  BarChart3,
  AlertTriangle,
  Database,
  Layers3,
  Code2,
  Server,
  Cpu,
  CheckCircle2,
} from "lucide-react";
import Navbar from "../components/Navbar";
const capabilities = [
  {
    icon: BarChart3,
    title: "Traditional Metrics",
    description:
      "Evaluate translations using reference-based metrics such as BLEU, chrF, METEOR, TER, BERTScore, and COMET.",
  },
  {
    icon: Search,
    title: "Reference-Free Evaluation",
    description:
      "Use semantic similarity, word alignment, terminology, entity preservation, length ratio, and untranslated-token signals when a reference is unavailable.",
  },
  {
    icon: Database,
    title: "Evidence Retrieval",
    description:
      "Retrieve relevant translation knowledge from indexed sources to support contextual evaluation.",
  },
  {
    icon: BrainCircuit,
    title: "Evidence-Grounded LLM",
    description:
      "Evaluate multiple translation quality dimensions using an LLM together with retrieved evidence.",
  },
  {
    icon: AlertTriangle,
    title: "MQM Error Analysis",
    description:
      "Identify translation errors and classify them according to the MQM error taxonomy and severity.",
  },
  {
    icon: Layers3,
    title: "Score Fusion",
    description:
      "Combine multiple evaluation signals into a final translation quality score.",
  },
];

const technologies = [
  {
    icon: Code2,
    name: "React",
    description: "Interactive evaluation interface",
  },
  {
    icon: Server,
    name: "FastAPI",
    description: "Backend evaluation pipeline",
  },
  {
    icon: Cpu,
    name: "Python",
    description: "Metrics and NLP processing",
  },
  {
    icon: Database,
    name: "FAISS / ChromaDB",
    description: "Retrieval and vector indexing",
  },
  {
    icon: BrainCircuit,
    name: "Gemini",
    description: "LLM-based evaluation",
  },
  {
    icon: Sparkles,
    name: "Multilingual Embeddings",
    description: "Semantic representation and retrieval",
  },
];

function AboutPage() {
  return (
    <div className="min-h-screen bg-[#050816] text-white">
        <Navbar />
      {/* Hero */}
      <section className="mx-auto max-w-[1200px] px-6 pb-16 pt-14">

        <div className="max-w-3xl">

          <p className="mb-3 text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
            About RAG-MTE
          </p>

          <h1 className="text-4xl font-bold tracking-tight md:text-5xl">
            A multi-signal approach to
            <span className="bg-gradient-to-r from-violet-400 to-blue-400 bg-clip-text text-transparent">
              {" "}machine translation evaluation
            </span>
          </h1>

          <p className="mt-5 max-w-2xl text-sm leading-7 text-slate-400 md:text-base">
            RAG-MTE is a Retrieval-Augmented Machine Translation
            Evaluation system designed to analyze machine-translated
            text using metrics, retrieved evidence, LLM evaluation,
            MQM error analysis, and score fusion.
          </p>

        </div>

      </section>

      {/* What is RAG-MTE */}
      <section className="border-y border-white/5 bg-white/[0.015]">

        <div className="mx-auto max-w-[1200px] px-6 py-16">

          <div className="grid gap-10 md:grid-cols-2 md:items-center">

            <div>

              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
                What is RAG-MTE?
              </p>

              <h2 className="mt-3 text-2xl font-bold md:text-3xl">
                Translation evaluation beyond a single metric
              </h2>

              <p className="mt-4 text-sm leading-7 text-slate-400">
                Machine translation quality can involve several
                different aspects. RAG-MTE brings these signals
                together in one evaluation pipeline so that a
                translation can be examined from multiple
                perspectives.
              </p>

              <p className="mt-4 text-sm leading-7 text-slate-400">
                The system can evaluate both individual sentences
                and uploaded translation datasets, while exposing
                the intermediate evaluation information behind the
                final result.
              </p>

            </div>

            <div className="rounded-3xl border border-violet-500/20 bg-gradient-to-br from-violet-500/[0.08] to-blue-500/[0.05] p-7">

              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-violet-500/10 text-violet-400">
                <Sparkles size={22} />
              </div>

              <h3 className="mt-5 text-lg font-semibold">
                One evaluation workbench
              </h3>

              <p className="mt-3 text-sm leading-6 text-slate-400">
                Input a sentence or upload a dataset and inspect
                the complete evaluation—from retrieved evidence
                and metrics to LLM judgments, MQM errors, and the
                final score.
              </p>

              <div className="mt-6 space-y-3">

                <Feature text="Single-sentence evaluation" />
                <Feature text="Dataset evaluation" />
                <Feature text="Evidence-backed analysis" />
                <Feature text="Detailed sentence-level results" />

              </div>

            </div>

          </div>

        </div>

      </section>

      {/* Capabilities */}
      <section className="mx-auto max-w-[1200px] px-6 py-16">

        <div className="mb-10 max-w-2xl">

          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
            Core Capabilities
          </p>

          <h2 className="mt-2 text-2xl font-bold md:text-3xl">
            What RAG-MTE evaluates
          </h2>

          <p className="mt-3 text-sm leading-6 text-slate-400">
            Different components provide complementary information
            about translation quality.
          </p>

        </div>

        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">

          {capabilities.map((item) => {
            const Icon = item.icon;

            return (
              <div
                key={item.title}
                className="
                  rounded-2xl
                  border border-white/10
                  bg-[#080b1b]
                  p-5
                  transition
                  hover:border-violet-500/30
                  hover:bg-white/[0.035]
                "
              >

                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-500/10 text-violet-400">
                  <Icon size={18} />
                </div>

                <h3 className="mt-4 text-sm font-semibold">
                  {item.title}
                </h3>

                <p className="mt-2 text-xs leading-6 text-slate-500">
                  {item.description}
                </p>

              </div>
            );
          })}

        </div>

      </section>

      {/* Input Types */}
      <section className="border-y border-white/5 bg-white/[0.015]">

        <div className="mx-auto max-w-[1200px] px-6 py-16">

          <div className="mb-10">

            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
              Evaluation Modes
            </p>

            <h2 className="mt-2 text-2xl font-bold md:text-3xl">
              Evaluate one sentence or an entire dataset
            </h2>

          </div>

          <div className="grid gap-6 md:grid-cols-2">

            <ModeCard
              number="01"
              title="Single Sentence"
              description="Enter a source sentence, machine translation, and optionally a reference translation to inspect a complete sentence-level evaluation."
              points={[
                "Translation comparison",
                "Traditional metrics",
                "Reference-free metrics",
                "Retrieved evidence",
                "LLM evaluation",
                "MQM error analysis",
              ]}
            />

            <ModeCard
              number="02"
              title="Dataset Upload"
              description="Upload a supported translation dataset and evaluate its sentences through the same evaluation pipeline."
              points={[
                "Dataset-level summary",
                "Average evaluation score",
                "Quality distribution",
                "Sentence results table",
                "Individual sentence details",
                "Complete evaluation signals",
              ]}
            />

          </div>

        </div>

      </section>

      {/* Technology */}
      <section className="mx-auto max-w-[1200px] px-6 py-16">

        <div className="mb-10">

          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
            Technology
          </p>

          <h2 className="mt-2 text-2xl font-bold md:text-3xl">
            Built as an end-to-end evaluation system
          </h2>

          <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-400">
            The system combines a web interface with an NLP and
            retrieval-based backend pipeline.
          </p>

        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">

          {technologies.map((technology) => {
            const Icon = technology.icon;

            return (
              <div
                key={technology.name}
                className="flex items-center gap-4 rounded-2xl border border-white/10 bg-[#080b1b] p-5"
              >

                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-white/10 bg-white/[0.03] text-violet-400">
                  <Icon size={18} />
                </div>

                <div>

                  <h3 className="text-sm font-semibold">
                    {technology.name}
                  </h3>

                  <p className="mt-1 text-[11px] text-slate-500">
                    {technology.description}
                  </p>

                </div>

              </div>
            );
          })}

        </div>

      </section>

      {/* Closing */}
      <section className="mx-auto max-w-[1200px] px-6 pb-20">

        <div className="rounded-3xl border border-white/10 bg-[#080b1b] p-8 text-center md:p-12">

          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-violet-500/10 text-violet-400">
            <CheckCircle2 size={22} />
          </div>

          <h2 className="mt-5 text-2xl font-bold">
            Explore the evaluation workbench
          </h2>

          <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-slate-500">
            Enter a translation or upload a dataset to explore
            the complete RAG-MTE evaluation pipeline.
          </p>

        </div>

      </section>

    </div>
  );
}

function Feature({ text }) {
  return (
    <div className="flex items-center gap-2 text-xs text-slate-300">

      <CheckCircle2
        size={14}
        className="shrink-0 text-emerald-400"
      />

      <span>{text}</span>

    </div>
  );
}

function ModeCard({
  number,
  title,
  description,
  points,
}) {
  return (
    <div className="rounded-3xl border border-white/10 bg-[#080b1b] p-6">

      <div className="flex items-center gap-3">

        <span className="text-[10px] font-bold tracking-[0.2em] text-violet-400">
          {number}
        </span>

        <h3 className="text-lg font-semibold">
          {title}
        </h3>

      </div>

      <p className="mt-4 text-sm leading-6 text-slate-500">
        {description}
      </p>

      <div className="mt-6 grid gap-3 sm:grid-cols-2">

        {points.map((point) => (
          <div
            key={point}
            className="flex items-center gap-2 text-xs text-slate-400"
          >
            <CheckCircle2
              size={13}
              className="text-violet-400"
            />

            <span>{point}</span>
          </div>
        ))}

      </div>

    </div>
  );
}

export default AboutPage;