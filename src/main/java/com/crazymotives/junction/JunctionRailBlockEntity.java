package com.crazymotives.junction;

import java.util.HashMap;
import java.util.Map;

import com.mojang.serialization.Codec;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.RailShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.storage.ValueInput;
import net.minecraft.world.level.storage.ValueOutput;
import org.jspecify.annotations.Nullable;

/** Stores a junction's routing table: destination name -&gt; exit direction. */
public class JunctionRailBlockEntity extends BlockEntity {

	private static final Codec<Map<String, Direction>> ROUTES_CODEC =
			Codec.unboundedMap(Codec.STRING, Direction.CODEC);

	/** The four horizontal directions, in cycling order, followed by "off" (null). */
	private static final Direction[] CYCLE = {
			Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST };

	private final Map<String, Direction> routes = new HashMap<>();
	private @Nullable Direction redstoneExit;
	/**
	 * The shape the junction returns to when it is not actively routing a cart.
	 * Without this a switch that has thrown a cart onto a branch <em>stays</em>
	 * bent, and the next cart on the main line is derailed onto the branch -
	 * measured on a live server before this field existed.
	 */
	private @Nullable RailShape idleShape;
	/** True between "a cart was routed" and "the switch sprang back". */
	private boolean routing;

	public JunctionRailBlockEntity(BlockPos pos, BlockState state) {
		super(ModJunction.JUNCTION_RAIL_BLOCK_ENTITY, pos, state);
	}

	public @Nullable Direction getBinding(String destination) {
		return this.routes.get(destination);
	}

	public void setBinding(String destination, Direction direction) {
		this.routes.put(destination, direction);
		this.setChanged();
	}

	public void removeBinding(String destination) {
		if (this.routes.remove(destination) != null) {
			this.setChanged();
		}
	}

	/** @return the shape to fall back to, or {@code null} if none has been recorded. */
	public @Nullable RailShape getIdleShape() {
		return this.idleShape;
	}

	/** Records the junction's resting shape (its shape when nothing is routing). */
	public void setIdleShape(RailShape shape) {
		if (this.idleShape != shape) {
			this.idleShape = shape;
			this.setChanged();
		}
	}

	public boolean isRouting() {
		return this.routing;
	}

	public void setRouting(boolean routing) {
		this.routing = routing;
	}

	public @Nullable Direction getRedstoneExit() {
		return this.redstoneExit;
	}

	/** north -&gt; east -&gt; south -&gt; west -&gt; off -&gt; north ... */
	public @Nullable Direction cycleRedstoneExit() {
		if (this.redstoneExit == null) {
			this.redstoneExit = CYCLE[0];
		} else {
			int i = 0;
			while (i < CYCLE.length && CYCLE[i] != this.redstoneExit) {
				i++;
			}
			this.redstoneExit = i + 1 < CYCLE.length ? CYCLE[i + 1] : null;
		}
		this.setChanged();
		return this.redstoneExit;
	}

	private static @Nullable RailShape shapeByName(String name) {
		for (RailShape shape : RailShape.values()) {
			if (shape.getSerializedName().equals(name)) {
				return shape;
			}
		}
		return null;
	}

	@Override
	protected void saveAdditional(ValueOutput output) {
		super.saveAdditional(output);
		if (!this.routes.isEmpty()) {
			output.store("Routes", ROUTES_CODEC, this.routes);
		}
		if (this.redstoneExit != null) {
			output.putString("RedstoneExit", this.redstoneExit.getSerializedName());
		}
		if (this.idleShape != null) {
			output.putString("IdleShape", this.idleShape.getSerializedName());
		}
	}

	@Override
	protected void loadAdditional(ValueInput input) {
		super.loadAdditional(input);
		this.routes.clear();
		input.read("Routes", ROUTES_CODEC).ifPresent(this.routes::putAll);
		this.redstoneExit = input.getString("RedstoneExit").map(Direction::byName).orElse(null);
		this.idleShape = input.getString("IdleShape").map(JunctionRailBlockEntity::shapeByName).orElse(null);
	}
}
