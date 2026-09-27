import {
  Languages,
  ChevronDown,
} from "lucide-react";
import { NavLink } from "react-router-dom";
function Navbar() {
  return (
    <header className="border-b border-white/10 bg-[#050816]/95">
      <div className="mx-auto flex h-[72px] max-w-[1500px] items-center justify-between px-6">

         {/* Logo + Brand */}
        <NavLink
          to="/"
          className="flex items-center gap-3"
        >

          <img
            src="/rag-mte-logo.png"
            alt="RAG-MTE"
            className="h-10 w-10 object-contain"
          />

          <div>
            <h1 className="text-lg font-bold tracking-wide">
              RAG-MTE
            </h1>

            <p className="text-[10px] text-slate-500">
              Retrieval-Augmented Machine Translation Evaluation
            </p>
          </div>

         </NavLink>


        {/* Navigation */}
        <nav className="hidden items-center gap-2 md:flex">

          <NavLink
            to="/"
            className={({ isActive }) =>
              `
              rounded-lg px-6 py-2.5 text-sm font-semibold
              transition
              ${
                isActive
                  ? "bg-violet-600 text-white shadow-lg shadow-violet-900/20"
                  : "text-slate-400 hover:bg-white/5 hover:text-white"
              }
              `
            }
          >
            Evaluate
          </NavLink>


          <NavLink
            to="/how-it-works"
            className={({ isActive }) =>
              `
              rounded-lg px-5 py-2.5 text-sm
              transition
              ${
                isActive
                  ? "bg-violet-600 text-white shadow-lg shadow-violet-900/20"
                  : "text-slate-400 hover:bg-white/5 hover:text-white"
              }
              `
            }
          >
            How it works
          </NavLink>


          <NavLink
            to="/about"
            className={({ isActive }) =>
              `
              rounded-lg px-5 py-2.5 text-sm
              transition
              ${
                isActive
                  ? "bg-violet-600 text-white shadow-lg shadow-violet-900/20"
                  : "text-slate-400 hover:bg-white/5 hover:text-white"
              }
              `
            }
          >
            About
          </NavLink>

        </nav>


        {/* Language */}
        <button
          type="button"
          className="
            flex items-center gap-2
            rounded-xl
            border border-white/10
            bg-white/[0.02]
            px-4 py-2.5
            text-sm text-slate-300
            transition
            hover:border-violet-500/40
            hover:bg-white/[0.04]
          "
        >

          <Languages size={16} />

          <span>
            English → Hindi
          </span>

          <ChevronDown
            size={15}
            className="text-slate-500"
          />

        </button>

      </div>

    </header>
  );
}

export default Navbar;