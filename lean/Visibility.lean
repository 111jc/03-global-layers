import Std.Tactic

namespace Visibility

/-- Zero-based keys. The current position is one of the w allowed keys. -/
def allowed (n w q k : Nat) : Prop :=
  q < n ∧ k ≤ q ∧ q - k < w

theorem mask_interval {n w q k : Nat} (hq : q < n) :
    allowed n w q k ↔ q + 1 - w ≤ k ∧ k < q + 1 := by
  unfold allowed
  omega

/-- Cardinality of the half-open interval of visible integer keys at q. -/
def rowWidth (w q : Nat) := q + 1 - (q + 1 - w)

theorem row_width (w q : Nat) : rowWidth w q = min w (q + 1) := by
  unfold rowWidth
  omega

theorem full_row {n q : Nat} (hq : q < n) : rowWidth n q = q + 1 := by
  rw [row_width]
  omega

/-- Sum of direct (query,key) pairs for this window at sequence length n. -/
def pairs : Nat → Nat → Nat
  | 0, _ => 0
  | n + 1, w => pairs n w + rowWidth w n

def layoutPairs (n w : Nat) : List Bool → Nat
  | [] => 0
  | b :: rest => (if b then pairs n n else pairs n w) + layoutPairs n w rest

theorem equal_budget {n w : Nat} {xs ys : List Bool} (p : xs.Perm ys) :
    layoutPairs n w xs = layoutPairs n w ys := by
  induction p with
  | nil => rfl
  | cons _ _ ih => simp [layoutPairs, ih]
  | swap a b l => simp [layoutPairs, Nat.add_left_comm]
  | trans _ _ ih₁ ih₂ => exact ih₁.trans ih₂

#print axioms mask_interval
#print axioms row_width
#print axioms full_row
#print axioms equal_budget

end Visibility
