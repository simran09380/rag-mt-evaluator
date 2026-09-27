import {
  ArrowDown,
  Database,
  FileSearch,
  Languages,
  Search,
  Layers3,
  Network,
  GitBranch,
  BarChart3,
  BrainCircuit,
  AlertTriangle,
  Calculator,
  CheckCircle2,
  Sparkles,
} from "lucide-react";
import Navbar from "../components/Navbar";


const pipelineStages = [
  {
    number: "01",
    title: "Data Ingestion",
    description:
      "The system accepts a translation sentence or dataset and prepares the input for evaluation.",
    icon: Database,
  },
  {
    number: "02",
    title: "Linguistic Preprocessing",
    description:
      "The source and translation are processed using normalization, segmentation, tokenization, language analysis, terminology extraction, and entity detection.",
    icon: Languages,
  },
  {
    number: "03",
    title: "Query Generation",
    description:
      "Multiple queries are generated from the input, including sentence, keyword, terminology, entity, and semantic queries.",
    icon: Search,
  },
  {
    number: "04",
    title: "Document Chunking",
    description:
      "Relevant information is organized into sentence, parallel-sentence, terminology, entity, paragraph, and section chunks.",
    icon: Layers3,
  },
  {
    number: "05",
    title: "Embeddings & Indexing",
    description:
      "Chunks are represented using multilingual embeddings and indexed for efficient retrieval.",
    icon: Network,
  },
  {
    number: "06",
    title: "Hybrid Retrieval",
    description:
      "The system combines lexical and dense retrieval to find relevant evidence from the evaluation knowledge base.",
    icon: GitBranch,
  },
  {
    number: "07",
    title: "Reranking",
    description:
      "Retrieved candidates are reranked using semantic, language-pair, terminology, entity, authority, and verification signals.",
    icon: BarChart3,
  },
  {
    number: "08",
    title: "Traditional Metrics",
    description:
      "Reference-based and reference-free metrics are calculated to measure different aspects of translation quality.",
    icon: BarChart3,
  },
  {
    number: "09",
    title: "LLM Evaluation",
    description:
      "An evidence-grounded LLM evaluates multiple quality dimensions such as accuracy, fluency, terminology, entities, style, omissions, and additions.",
    icon: BrainCircuit,
  },
  {
    number: "10",
    title: "MQM Error Classification",
    description:
      "Translation errors are identified and classified using the MQM framework with severity-based penalties.",
    icon: AlertTriangle,
  },
];

function HowItWorksPage() {
  return (
    <div className="min-h-screen bg-[#050816] text-white">

              <Navbar />
      {/* Hero */}
      <section className="mx-auto max-w-[1200px] px-6 pb-16 pt-14">

        <div className="max-w-3xl">

          <p className="mb-3 text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
            How RAG-MTE Works
          </p>

          <h1 className="text-4xl font-bold tracking-tight md:text-5xl">
            From translation input to
            <span className="bg-gradient-to-r from-violet-400 to-blue-400 bg-clip-text text-transparent">
              {" "}evidence-backed evaluation
            </span>
          </h1>

          <p className="mt-5 max-w-2xl text-sm leading-7 text-slate-400 md:text-base">
            RAG-MTE evaluates machine translation through a multi-stage
            pipeline that combines retrieval, traditional metrics,
            evidence-grounded LLM evaluation, MQM error analysis, and
            score fusion.
          </p>

        </div>

        {/* Flow */}
        <div className="mt-12 rounded-3xl border border-white/10 bg-white/[0.025] p-6 md:p-8">

          <div className="flex flex-col items-center justify-center gap-3 md:flex-row">

            <FlowBox
              icon={FileSearch}
              title="Translation"
              subtitle="Source + MT Output"
            />

            <ArrowDown className="rotate-0 text-violet-400 md:-rotate-90" size={20} />

            <FlowBox
              icon={Search}
              title="Retrieve"
              subtitle="Relevant Evidence"
            />

            <ArrowDown className="rotate-0 text-violet-400 md:-rotate-90" size={20} />

            <FlowBox
              icon={BrainCircuit}
              title="Evaluate"
              subtitle="Metrics + LLM + MQM"
            />

            <ArrowDown className="rotate-0 text-violet-400 md:-rotate-90" size={20} />

            <FlowBox
              icon={Calculator}
              title="Final Score"
              subtitle="Fused Evaluation"
            />

          </div>

        </div>
      </section>

      {/* Pipeline */}
      <section className="border-y border-white/5 bg-white/[0.015]">

        <div className="mx-auto max-w-[1200px] px-6 py-16">

          <div className="mb-10 max-w-2xl">

            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
              Evaluation Pipeline
            </p>

            <h2 className="mt-2 text-2xl font-bold md:text-3xl">
              10 stages of translation evaluation
            </h2>

            <p className="mt-3 text-sm leading-6 text-slate-400">
              Each stage contributes a different signal to the final
              evaluation of the machine translation.
            </p>

          </div>

          <div className="grid gap-4 md:grid-cols-2">

            {pipelineStages.map((stage) => {
              const Icon = stage.icon;

              return (
                
                <div
                  key={stage.number}
                  className="
                    group rounded-2xl
                    border border-white/10
                    bg-[#080b1b]
                    p-5
                    transition
                    hover:border-violet-500/30
                    hover:bg-white/[0.035]
                  "
                >

                  <div className="flex gap-4">

                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-violet-500/20 bg-violet-500/10 text-violet-400">
                      <Icon size={19} />
                    </div>

                    <div className="flex-1">

                      <div className="flex items-center gap-3">

                        <span className="text-[10px] font-bold tracking-widest text-violet-400">
                          {stage.number}
                        </span>

                        <h3 className="text-sm font-semibold text-white">
                          {stage.title}
                        </h3>

                      </div>

                      <p className="mt-2 text-xs leading-6 text-slate-500">
                        {stage.description}
                      </p>

                    </div>

                  </div>

                </div>
              );
            })}

          </div>

        </div>

      </section>

      {/* Evaluation Signals */}
      <section className="mx-auto max-w-[1200px] px-6 py-16">

        <div className="mb-10">

          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
            Evaluation Signals
          </p>

          <h2 className="mt-2 text-2xl font-bold md:text-3xl">
            Multiple signals, one evaluation
          </h2>

          <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-400">
            RAG-MTE combines complementary evaluation signals instead of
            relying on a single metric.
          </p>

        </div>

        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-4">

          <SignalCard
            icon={BarChart3}
            title="Traditional Metrics"
            text="Reference-based and reference-free metrics provide quantitative quality signals."
          />

          <SignalCard
            icon={Search}
            title="Retrieved Evidence"
            text="Relevant knowledge is retrieved to provide contextual evidence for evaluation."
          />

          <SignalCard
            icon={BrainCircuit}
            title="LLM Evaluation"
            text="An LLM evaluates multiple translation quality dimensions using available evidence."
          />

          <SignalCard
            icon={AlertTriangle}
            title="MQM Analysis"
            text="Translation errors are classified and weighted according to their severity."
          />

        </div>

      </section>

      {/* Final Evaluation */}
      <section className="mx-auto max-w-[1200px] px-6 pb-20">

        <div className="overflow-hidden rounded-3xl border border-violet-500/20 bg-gradient-to-br from-violet-500/[0.08] to-blue-500/[0.05] p-8 md:p-10">

          <div className="grid gap-10 md:grid-cols-2 md:items-center">

            <div>

              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-400">
                Final Evaluation
              </p>

              <h2 className="mt-3 text-2xl font-bold md:text-3xl">
                From multiple signals to a final quality score
              </h2>

              <p className="mt-4 text-sm leading-7 text-slate-400">
                The evaluation signals are combined through score fusion
                to produce the final translation quality result along
                with supporting evaluation details.
              </p>

            </div>

            <div className="rounded-2xl border border-white/10 bg-[#050816]/70 p-5">

              <ResultRow
                label="Traditional Metrics"
                icon={BarChart3}
              />

              <ResultRow
                label="Evidence Agreement"
                icon={Search}
              />

              <ResultRow
                label="Semantic Adequacy"
                icon={Network}
              />

              <ResultRow
                label="LLM Evaluation"
                icon={BrainCircuit}
              />

              <ResultRow
                label="MQM Penalty"
                icon={AlertTriangle}
                last
              />

              <div className="my-5 border-t border-white/10" />

              <div className="flex items-center justify-between">

                <div className="flex items-center gap-2">

                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-500/10 text-violet-400">
                    <Sparkles size={15} />
                  </div>

                  <span className="text-sm font-semibold">
                    Final Evaluation
                  </span>

                </div>

                <CheckCircle2
                  size={18}
                  className="text-emerald-400"
                />

              </div>

            </div>

          </div>

        </div>

      </section>

    </div>
  );
}

function FlowBox({ icon: Icon, title, subtitle }) {
  return (
    <div className="w-full rounded-2xl border border-white/10 bg-[#080b1b] px-5 py-4 text-center md:w-[190px]">

      <div className="mx-auto flex h-9 w-9 items-center justify-center rounded-lg bg-violet-500/10 text-violet-400">
        <Icon size={17} />
      </div>

      <p className="mt-2 text-xs font-semibold text-white">
        {title}
      </p>

      <p className="mt-1 text-[10px] text-slate-500">
        {subtitle}
      </p>

    </div>
  );
}

function SignalCard({ icon: Icon, title, text }) {
  return (
    <div className="rounded-2xl border border-white/10 bg-[#080b1b] p-5">

      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-500/10 text-violet-400">
        <Icon size={18} />
      </div>

      <h3 className="mt-4 text-sm font-semibold">
        {title}
      </h3>

      <p className="mt-2 text-xs leading-6 text-slate-500">
        {text}
      </p>

    </div>
  );
}

function ResultRow({ label, icon: Icon, last = false }) {
  return (
    <div
      className={`flex items-center gap-3 ${
        last ? "" : "mb-4"
      }`}
    >

      <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/10 bg-white/[0.03] text-slate-400">
        <Icon size={14} />
      </div>

      <span className="text-xs text-slate-300">
        {label}
      </span>

    </div>
  );
}

export default HowItWorksPage;