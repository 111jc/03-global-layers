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

/-- Enumerate the half-open interval in increasing order, with unit stride. -/
def keys (w q : Nat) : List Nat := List.range' (q + 1 - w) (rowWidth w q)

theorem mem_keys {n w q k : Nat} (hq : q < n) :
    k ∈ keys w q ↔ allowed n w q k := by
  rw [mask_interval hq]
  unfold keys rowWidth
  rw [List.mem_range']
  simp only [Nat.one_mul]
  constructor
  · rintro ⟨i, hi, hk⟩
    omega
  · intro h
    exact ⟨k - (q + 1 - w), by omega, by omega⟩

theorem keys_length (w q : Nat) : (keys w q).length = min w (q + 1) := by
  simp [keys, row_width]

private theorem count_partition (xs : List Bool) :
    xs.count true + xs.count false = xs.length := by
  induction xs with
  | nil => decide
  | cons b xs ih =>
    cases b <;> simp [List.count_cons] at * <;> omega

theorem equal_budget_of_count {n w : Nat} {xs ys : List Bool}
    (hLength : xs.length = ys.length) (hGlobal : xs.count true = ys.count true) :
    layoutPairs n w xs = layoutPairs n w ys := by
  apply equal_budget
  apply List.perm_iff_count.mpr
  intro b
  cases b with
  | true => exact hGlobal
  | false =>
    have hx := count_partition xs
    have hy := count_partition ys
    omega

#print axioms mask_interval
#print axioms row_width
#print axioms full_row
#print axioms equal_budget
#print axioms mem_keys
#print axioms keys_length
#print axioms equal_budget_of_count

end Visibility
