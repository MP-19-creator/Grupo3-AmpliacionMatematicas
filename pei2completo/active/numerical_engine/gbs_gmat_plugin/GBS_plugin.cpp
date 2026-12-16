#include "GBS.hpp"

class SpiceOrbitKernelReader;
#include "Integrator.hpp"
#include "Factory.hpp"
#include "MessageInterface.hpp"
#include "PropagatorException.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>

// ---------------------------------------------------------------------------
// Propagador GBS (Gragg-Bulirsch-Stoer) para GMAT con paso adaptativo.
//
// Cada paso de tamaño H usa los niveles N = 1, 2, ..., NL_MAX del punto medio
// modificado de Gragg (gbs::modified_midpoint, 2N subpasos) y la extrapolación
// de Richardson (gbs::richardson_extrapolation). El error se estima con la
// diferencia entre las dos últimas extrapolaciones y se normaliza igual que en
// los RungeKutta de GMAT (error relativo del ODEModel), así que Prop.Accuracy
// significa lo mismo para GBS que para RungeKutta89.
//
// Control de paso (como RungeKutta::AdaptStep de GMAT):
//   * error <= Accuracy -> se acepta el paso y H crece (hasta MaxStep)
//   * error >  Accuracy -> se rechaza y se repite con H menor (hasta MinStep)
// ---------------------------------------------------------------------------
class GBS : public Integrator
{
public:
   static constexpr int NL_MAX = 8;          // niveles máximos de extrapolación
   static constexpr Real SAFETY = 0.9;       // factor de seguridad del controlador
   static constexpr Real MAX_GROWTH = 4.0;   // H_nuevo <= 4 H
   static constexpr Real MIN_SHRINK = 0.1;   // H_nuevo >= 0.1 H

   GBS(const std::string &nomme = "") : Integrator("GBS", nomme), lastError(0.0), levelsUsed(NL_MAX)
   {
      parameterCount = IntegratorParamCount;
      typeSource = "GBS";
   }
   GBS(const GBS &other) : Integrator(other), lastError(other.lastError), levelsUsed(other.levelsUsed)
   {
      parameterCount = IntegratorParamCount;
      isInitialized = false;
   }
   GBS &operator=(const GBS &other)
   {
      if (this != &other)
      {
         Integrator::operator=(other);
         lastError = other.lastError;
         levelsUsed = other.levelsUsed;
         isInitialized = false;
      }
      return *this;
   }
   virtual ~GBS() = default;

   GmatBase *Clone() const override { return new GBS(*this); }

   bool Initialize() override
   {
      Propagator::Initialize();
      isInitialized = false;
      if (physicalModel)
      {
         dimension = physicalModel->GetDimension();
         ddt = physicalModel->GetDerivativeArray();
         candidate.assign(dimension, 0.0);
         diffs.assign(dimension, 0.0);
         isInitialized = (dimension > 0 && ddt != nullptr);
      }
      return isInitialized;
   }

   // Paso adaptativo: avanza un paso aceptado (stepTaken puede ser < stepSize pedido)
   bool Step() override
   {
      if (!isInitialized || !physicalModel || dimension <= 0 || stepSize == 0.0)
         return false;

      if (std::fabs(stepSize) < minimumStep && !finalStep)
         stepSize = (stepSize > 0.0) ? minimumStep : -minimumStep;
      if (std::fabs(stepSize) > maximumStep)
         stepSize = (stepSize > 0.0) ? maximumStep : -maximumStep;

      // Límite que imponen las fuerzas (p. ej. fin de un tramo de empuje)
      const Real forceMaxStep = physicalModel->GetForceMaxStep(stepSize > 0.0);
      if (std::fabs(stepSize) > std::fabs(forceMaxStep))
         stepSize = forceMaxStep;

      bool accepted = false;
      do
      {
         if (!RawStep())
            return false;
         const Real err = EstimateError();
         stepTaken = stepSize;
         accepted = AdaptStep(err);
         if (!accepted && stepAttempts >= maxStepAttempts)
         {
            MessageInterface::ShowMessage("GBS: %d step attempts taken; max is %d\n",
                                          stepAttempts, maxStepAttempts);
            return false;
         }
      } while (!accepted);

      physicalModel->IncrementTime(stepTaken);
      return true;
   }

   // Avanza exactamente dt (lo usa el comando Propagate para el último paso y las paradas)
   bool Step(Real dt) override
   {
      timeleft = dt;
      Integer attempts = 0;
      while (true)
      {
         if (attempts > maxStepAttempts)
         {
            MessageInterface::ShowMessage("GBS: too many steps (%d) for a fixed interval\n", attempts);
            return false;
         }
         if (!Propagator::Step(timeleft))
            return false;
         const bool done = std::fabs(timeleft - stepTaken) <= smallestTime;
         timeleft -= stepTaken;
         ++attempts;
         if (done)
            return true;
      }
   }

   // Un paso GBS de tamaño stepSize sin control: deja candidate y diffs
   bool RawStep() override
   {
      if (inState != physicalModel->GetState())
         std::memcpy(inState, physicalModel->GetState(), sizeof(Real) * dimension);
      physicalModel->SetDirection(stepSize > 0.0 ? 1.0 : -1.0);

      // Se integra el incremento D = U - U0 (D(0) = 0) en vez del estado: así las
      // diferencias entre extrapolaciones no arrastran el redondeo de |U0| (~1e6 km),
      // que con Accuracy ~1e-12 relativo al avance del paso haría imposible converger.
      const gbs::Vec U0(inState, inState + dimension);
      const gbs::Vec D0(dimension, 0.0);
      scratch.resize(dimension);
      bool fmOk = true;
      auto rhs = [this, &U0, &fmOk](const gbs::Vec &D, double t_off) -> gbs::Vec {
         for (Integer i = 0; i < dimension; ++i)
            scratch[i] = U0[i] + D[i];
         if (!physicalModel->GetDerivatives(scratch.data(), t_off, 1))
            fmOk = false;
         return gbs::Vec(ddt, ddt + dimension);
      };

      std::vector<int> levels;
      std::vector<gbs::Vec> sols;
      levels.reserve(NL_MAX);
      sols.reserve(NL_MAX);

      gbs::Vec prev, curr;
      lastError = 0.0;
      levelsUsed = 0;
      for (int N = 1; N <= NL_MAX; ++N)
      {
         levels.push_back(N);
         sols.push_back(gbs::modified_midpoint(rhs, 0.0, stepSize, D0, N));
         if (!fmOk)
            return false;
         curr = gbs::richardson_extrapolation(levels, sols);
         levelsUsed = N;
         if (N >= 2)
         {
            for (Integer i = 0; i < dimension; ++i)
            {
               diffs[i] = curr[i] - prev[i];
               candidate[i] = U0[i] + curr[i];
            }
            lastError = physicalModel->EstimateError(diffs.data(), candidate.data());
            // Convergencia temprana: no hace falta subir más niveles
            if (N >= 3 && lastError <= tolerance)
               break;
         }
         prev = curr;
      }
      for (Integer i = 0; i < dimension; ++i)
         candidate[i] = U0[i] + curr[i];
      return true;
   }

protected:
   Real EstimateError() override { return lastError; }

   bool AdaptStep(Real maxerror) override
   {
      // Orden del resultado extrapolado con k niveles: 2k -> exponente 1/(2k-1)
      const Real expo = 1.0 / (2.0 * levelsUsed - 1.0);

      if (maxerror > tolerance)
      {
         if (std::fabs(stepSize) <= minimumStep)
         {
            if (stopIfAccuracyViolated)
               throw PropagatorException(typeSource + ": Accuracy settings will be violated "
                                         "with current step size values.\n");
            if (!accuracyWarningTriggered)
            {
               accuracyWarningTriggered = true;
               MessageInterface::ShowMessage("**** Warning **** %s: Accuracy settings will be "
                                             "violated with current step size values.\n",
                                             typeSource.c_str());
            }
            std::memcpy(outState, candidate.data(), static_cast<size_t>(dimension) * sizeof(Real));
            stepAttempts = 0;
            return true;
         }
         Real factor = SAFETY * std::pow(tolerance / maxerror, expo);
         factor = std::max(MIN_SHRINK, std::min(factor, SAFETY));
         stepSize *= factor;
         if (std::fabs(stepSize) < minimumStep)
            stepSize = (stepSize < 0.0) ? -minimumStep : minimumStep;
         ++stepAttempts;
         return false;
      }

      std::memcpy(outState, candidate.data(), static_cast<size_t>(dimension) * sizeof(Real));
      stepAttempts = 0;

      Real factor = (maxerror > 0.0) ? SAFETY * std::pow(tolerance / maxerror, expo) : MAX_GROWTH;
      factor = std::max(1.0, std::min(factor, MAX_GROWTH));
      // Si convergió con pocos niveles, el paso puede crecer más deprisa
      if (levelsUsed <= 4)
         factor = std::max(factor, 2.0);
      stepSize *= factor;
      if (std::fabs(stepSize) > maximumStep)
         stepSize = (stepSize > 0.0) ? maximumStep : -maximumStep;
      return true;
   }

private:
   Real lastError;
   int levelsUsed;
   gbs::Vec candidate, diffs, scratch;
};

class GBSFactory : public Factory
{
public:
   GBSFactory() : Factory(Gmat::PROPAGATOR) { creatables.push_back("GBS"); }
   GBSFactory(StringArray list) : Factory(list, Gmat::PROPAGATOR) {}
   GBSFactory(const GBSFactory &other) : Factory(other) { if (creatables.empty()) creatables.push_back("GBS"); }
   virtual ~GBSFactory() = default;

   GmatBase *CreateObject(const std::string &ofType, const std::string &withName = "") override
   {
      return CreatePropagator(ofType, withName);
   }
   Propagator *CreatePropagator(const std::string &ofType, const std::string &withName = "") override
   {
      return (ofType == "GBS") ? new GBS(withName) : nullptr;
   }
};

#ifdef _WIN32
#define GBS_EXPORT __declspec(dllexport)
#else
#define GBS_EXPORT __attribute__((visibility("default")))
#endif

extern "C"
{
   GBS_EXPORT Integer GetFactoryCount() { return 1; }
   GBS_EXPORT Factory *GetFactoryPointer(Integer index) { return (index == 0) ? new GBSFactory() : nullptr; }
   GBS_EXPORT void SetMessageReceiver(MessageReceiver *mr) { MessageInterface::SetMessageReceiver(mr); }
}
