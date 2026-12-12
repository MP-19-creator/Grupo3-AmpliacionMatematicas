#include "GBS.hpp"

class SpiceOrbitKernelReader;
#include "Integrator.hpp"
#include "Factory.hpp"
#include "MessageInterface.hpp"

#include <cmath>
#include <cstring>

class GBS : public Integrator
{
public:
   GBS(const std::string &nomme = "") : Integrator("GBS", nomme), lastError(0.0)
   {
      parameterCount = IntegratorParamCount;
   }
   GBS(const GBS &other) : Integrator(other), lastError(other.lastError)
   {
      parameterCount = IntegratorParamCount;
      isInitialized = false;
   }
   GBS &operator=(const GBS &other)
   {
      if (this != &other) { Integrator::operator=(other); lastError = other.lastError; isInitialized = false; }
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
         isInitialized = (dimension > 0 && ddt != nullptr);
      }
      return isInitialized;
   }

   bool Step(Real dt) override
   {
      stepSize = dt;
      return Step();
   }

   bool Step() override
   {
      if (!isInitialized || !physicalModel || dimension <= 0 || stepSize == 0.0)
         return false;

      const gbs::Vec U0(inState, inState + dimension);
      auto rhs = [this](const gbs::Vec &U, double t_off) -> gbs::Vec {
         gbs::Vec state = U;
         physicalModel->GetDerivatives(state.data(), t_off, 1);
         const Real *deriv = physicalModel->GetDerivativeArray();
         return gbs::Vec(deriv, deriv + dimension);
      };

      const Real tol = (tolerance > 0.0) ? tolerance : 1.0e-8;
      gbs::Vec U1 = gbs::gbs_step_adaptive(rhs, 0.0, stepSize, U0, tol, 8, &lastError);

      std::memcpy(outState, U1.data(), static_cast<size_t>(dimension) * sizeof(Real));
      stepTaken = stepSize;
      physicalModel->IncrementTime(stepTaken);
      return true;
   }

   bool RawStep() override { return Step(); }

protected:
   Real EstimateError() override { return lastError; }
   bool AdaptStep(Real) override { return true; }

private:
   Real lastError;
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

extern "C"
{
   __declspec(dllexport) Integer GetFactoryCount() { return 1; }
   __declspec(dllexport) Factory *GetFactoryPointer(Integer index) { return (index == 0) ? new GBSFactory() : nullptr; }
   __declspec(dllexport) void SetMessageReceiver(MessageReceiver *mr) { MessageInterface::SetMessageReceiver(mr); }
}
