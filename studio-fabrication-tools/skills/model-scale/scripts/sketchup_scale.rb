# Run from SketchUp Ruby Console: load "/path/to/sketchup_scale.rb"
module StudioScale
  def self.run
    m = Sketchup.active_model
    return UI.messagebox("Save a separate working copy and exit nested editing first.") if
      m.path.empty? || m.active_path
    allowed = [Sketchup::Group, Sketchup::ComponentInstance, Sketchup::Face, Sketchup::Edge]
    selected = m.selection.to_a
    return UI.messagebox("Select root geometry, groups or components, without locked items.") if
      selected.empty? || selected.any? { |e| !allowed.any? { |t| e.is_a?(t) } || (e.respond_to?(:locked?) && e.locked?) }
    # Include an entire connected loose mesh, not just one incident face or edge.
    entities = selected.flat_map { |e| e.respond_to?(:all_connected) ? e.all_connected : [e] }.uniq
    r = UI.inputbox(["From denominator", "To denominator"], [1.0, 300.0], "Scale working copy")
    return unless r
    a, b = r.map(&:to_f)
    return UI.messagebox("Enter positive finite denominators.") unless
      a.finite? && b.finite? && a.positive? && b.positive? && (a / b).finite? && (a / b).positive?
    bounds = lambda do
      box = Geom::BoundingBox.new
      entities.each { |e| box.add(e.bounds) }
      box.diagonal.to_f
    end
    before = bounds.call
    m.start_operation("Scale model copy", true)
    begin
      origin = Geom::Point3d.new(0, 0, 0)
      f = a / b
      m.entities.transform_entities(Geom::Transformation.scaling(origin, f, f, f), entities)
      after = bounds.call
      raise "Bounds did not scale uniformly" if (after - before * f).abs > [0.001, before * f * 0.00001].max
      m.commit_operation
      UI.messagebox("Bounding diagonal: #{before.round(4)} → #{after.round(4)} inches. Inspect and save your copy.")
    rescue StandardError => e
      m.abort_operation
      UI.messagebox(e.message)
    end
  end
end
StudioScale.run
