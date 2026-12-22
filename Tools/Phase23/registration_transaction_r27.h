#pragma once
#include "gc_metadata_r27.h"

namespace guidexos { namespace registration27 {
// Factory owns allocation and construction. State contains the immutable
// record and remains at a stable address until readers have quiesced.
struct State { registration25::Record Record; };
template<class Factory>
bool PrepareAndPublish(Factory& factory, registration25::Registry& registry, State*& owner) {
    if (owner) return false;
    State* state = factory.NewState();
    if (!state) return false;
    void* manager = factory.NewManager();
    if (!manager) { factory.DeleteState(state); return false; }
    bool ready = factory.Prepare(*state, manager);
    if (ready) {
        state->Record.Manager = manager;
        ready = registration25::Validate(state->Record) == registration25::Status::Ok &&
            eh25::ValidateRoots(state->Record) && gc27::ValidateDescriptors(state->Record);
    }
    if (!ready || registry.Publish(&state->Record) != registration25::Status::Ok) {
        factory.DeleteManager(manager);
        factory.DeleteState(state);
        return false;
    }
    // No fallible work follows publication. The owner must outlive readers.
    owner = state;
    return true;
}
// Call only after detaching the registry and stopping all readers.
template<class Factory>
void ReleaseAfterQuiescence(Factory& factory, State*& owner) {
    if (!owner) return;
    factory.DeleteManager(owner->Record.Manager);
    factory.DeleteState(owner);
    owner = nullptr;
}
}} // namespace guidexos::registration27
