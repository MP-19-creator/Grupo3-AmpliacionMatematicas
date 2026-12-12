#pragma once

#include <cmath>
#include <functional>
#include <limits>
#include <vector>

namespace gbs {

using Vec = std::vector<double>;
using RHS = std::function<Vec(const Vec&, double)>;

// Punto medio modificado de Gragg (Euler + Leap-Frog 2N pasos + suavizado)
inline Vec modified_midpoint(const RHS& F, double t1, double t2, const Vec& U1, int N) {
   const int M = 2 * N;
   const double h = (t2 - t1) / static_cast<double>(M);
   const size_t n = U1.size();

   Vec U_prev = U1;
   Vec f0 = F(U_prev, t1);
   Vec U_curr(n);
   for (size_t k = 0; k < n; ++k) U_curr[k] = U_prev[k] + h * f0[k];

   Vec U_next = U_curr;
   for (int i = 1; i <= M; ++i) {
      Vec fi = F(U_curr, t1 + i * h);
      for (size_t k = 0; k < n; ++k) U_next[k] = U_prev[k] + 2.0 * h * fi[k];
      if (i < M) { U_prev.swap(U_curr); U_curr = U_next; }
   }

   Vec U_out(n);
   for (size_t k = 0; k < n; ++k) U_out[k] = 0.25 * (U_next[k] + 2.0 * U_curr[k] + U_prev[k]);
   return U_out;
}

// Extrapolacion de Richardson baricentrica en x_j = (1 / (2*N_j))^2 hacia h -> 0
inline Vec richardson_extrapolation(const std::vector<int>& N_levels, const std::vector<Vec>& U_levels) {
   const size_t nl = N_levels.size();
   if (nl == 1) return U_levels[0];

   std::vector<double> x(nl);
   for (size_t j = 0; j < nl; ++j) {
      double inv = 1.0 / (2.0 * static_cast<double>(N_levels[j]));
      x[j] = inv * inv;
   }

   const size_t n = U_levels[0].size();
   Vec num(n, 0.0);
   double den = 0.0;
   for (size_t j = 0; j < nl; ++j) {
      double prod = 1.0;
      for (size_t k = 0; k < nl; ++k)
         if (k != j) prod *= (x[j] - x[k]);
      double alpha = 1.0 / (prod * x[j]);
      for (size_t i = 0; i < n; ++i) num[i] += alpha * U_levels[j][i];
      den += alpha;
   }
   for (size_t i = 0; i < n; ++i) num[i] /= den;
   return num;
}

// Paso GBS adaptativo en niveles (secuencia armonica 1..nl_max+1) hasta ||U_c - U_cs||_2 <= tol
inline Vec gbs_step_adaptive(const RHS& F, double t1, double t2, const Vec& U1,
                             double tol = 1e-8, int nl_max = 8, double* out_err = nullptr) {
   std::vector<int> N_sub = {1, 2};
   std::vector<Vec> U_levels = {
      modified_midpoint(F, t1, t2, U1, 1),
      modified_midpoint(F, t1, t2, U1, 2)
   };

   Vec U_c = richardson_extrapolation(N_sub, U_levels);
   Vec U_cs = U_c;
   double err = std::numeric_limits<double>::infinity();

   for (int nl = 2; nl <= nl_max; ++nl) {
      int next_N = nl + 1;
      N_sub.push_back(next_N);
      U_levels.push_back(modified_midpoint(F, t1, t2, U1, next_N));
      U_cs = richardson_extrapolation(N_sub, U_levels);

      double s = 0.0;
      for (size_t i = 0; i < U_c.size(); ++i) { double d = U_c[i] - U_cs[i]; s += d * d; }
      err = std::sqrt(s);
      if (err <= tol) break;
      U_c = U_cs;
   }
   if (out_err) *out_err = err;
   return U_cs;
}

}  // namespace gbs
